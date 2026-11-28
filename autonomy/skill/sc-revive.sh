#!/usr/bin/env bash
# sc-revive.sh — ONE bounded autonomous agent run.
#
# Triggered every hour on the hour by sc-revive.timer AND by cron. Either path
# re-enables the other (self-heal); flock guarantees at most one run per hour.
# Deliberately dumb: no LLM logic lives here. Every failure is LOUD — ledger,
# heartbeat, and a rate-limited Mattermost alert — so "alive but failing" can
# never look like silence again (the 616-cycle failure that motivated this).
#
# Usage: sc-revive.sh [timer|cron|manual]
# Env:   SC_REVIVE_SMOKE=1          tiny end-to-end probe (binary+provider+auth)
#        SC_REVIVE_BUDGET_MIN=N     agent wall-clock budget (default 50)
#        SC_REVIVE_ALERT_FORCE=1    bypass the 1/hour alert rate limit
set -uo pipefail
export PATH="$HOME/.local/bin:$HOME/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
[ -n "${XDG_RUNTIME_DIR:-}" ] || { [ -d "/run/user/$(id -u)" ] && export XDG_RUNTIME_DIR="/run/user/$(id -u)"; }   # systemctl --user under cron
umask 077

TRIGGER="${1:-manual}"
KIT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$KIT_DIR/../.." && pwd)"
STATE_DIR="${SC_REVIVE_STATE:-$HOME/.local/share/sc-revive}"
LOG_DIR="$STATE_DIR/logs"; LEDGER="$STATE_DIR/runs.jsonl"; BEAT="$STATE_DIR/heartbeat"
STOP_FILE="${SC_REVIVE_STOP_FILE:-$HOME/.pi/agent/STOP}"
WORK_REPO="${SC_REVIVE_WORK_REPO:-$REPO}"
STATE_FILE="$REPO/autonomy/STATE.md"
BUDGET_MIN="${SC_REVIVE_BUDGET_MIN:-50}"
MODELS="${SC_REVIVE_MODELS:-$KIT_DIR/models.conf}"
SMOKE="${SC_REVIVE_SMOKE:-0}"
cron_line() {  # single source of truth; install.sh and selfheal both call --cron-line
  # Run as a transient SERVICE (not a scope): when the script exits, systemd kills anything
  # the agent left behind (KillMode=control-group) — the same guarantee the timer path has.
  # Preferred: a transient SERVICE so the cgroup reaps anything the agent leaves behind. Fallback: if the user
  # manager is unreachable, run directly (lock + timeout still apply; only orphan-reaping is lost).
  echo "0 * * * * if systemctl --user show-environment >/dev/null 2>&1; then systemd-run --user --quiet --wait --collect --working-directory=$WORK_REPO $HOME/.config/sc-revive/boot.sh $KIT_DIR $WORK_REPO cron; else $HOME/.config/sc-revive/boot.sh $KIT_DIR $WORK_REPO cron; fi >> $LOG_DIR/cron.log 2>&1"; }
if [ "${1:-}" = "--cron-line" ]; then cron_line; exit 0; fi
TIMESTAMP="$(date +%Y%m%dT%H%M%S)"
LOG="$LOG_DIR/revive-$TIMESTAMP.log"
mkdir -p "$LOG_DIR"

log() { echo "$(date -u +%FT%TZ) [sc-revive:$TRIGGER] $*" | tee -a "$LOG" >&2; }
now() { date +%s; }
killtree() { local p="$1" sig="$2" c; for c in $(pgrep -P "$p" 2>/dev/null); do killtree "$c" "$sig"; done; kill "-$sig" "$p" 2>/dev/null; }
ledger() { echo "$1" >> "$LEDGER"; }
hb_get() { local v; v="$(python3 -c 'import json,sys
try: print(json.load(open(sys.argv[1])).get(sys.argv[2], 0))
except Exception: print(0)' "$BEAT" "$1" 2>/dev/null || echo 0)"; v="${v//[^0-9]/}"; echo "${v:-0}"; }   # always a non-negative integer, never empty
hb_set() { python3 - "$BEAT" "$@" <<'PY' 2>/dev/null || true
import json, sys, time
p = sys.argv[1]; kv = sys.argv[2:]
try: d = json.load(open(p))
except Exception: d = {}
for i in range(0, len(kv), 2):
    try: d[kv[i]] = json.loads(kv[i+1])
    except Exception: d[kv[i]] = kv[i+1]
d["ts"] = time.time()
json.dump(d, open(p, "w"), indent=1)
PY
}

# ── Human stop beats everything (AGENTS.md doctrine) ─────────────────────────
if [ -e "$STOP_FILE" ]; then
  ledger "{\"ts\":\"$(date -u +%FT%TZ)\",\"trigger\":\"$TRIGGER\",\"result\":\"stopped_by_operator\"}"
  log "STOP file present ($STOP_FILE): operator stop honored, no run."
  exit 0
fi

# ── Single-run guard ─────────────────────────────────────────────────────────
exec 9>"$STATE_DIR/run.lock"
if ! flock -n 9; then
  log "another run holds the lock: skipping (this hour's run is already in progress)."
  exit 0
fi

# ── Toolchain self-test: fail loudly, never silently ─────────────────────────
MISSING=""; for t in flock timeout curl python3 git; do command -v "$t" >/dev/null 2>&1 || MISSING="$MISSING $t"; done
if [ -n "$MISSING" ]; then log "SELF-TEST FAILED: missing tools:$MISSING"; exit 2; fi

# ── Gap detection: how long since the last successful run? ───────────────────
LAST_OK="$(hb_get last_ok)"; GAP_MIN=0
[ "${LAST_OK:-0}" -gt 0 ] && GAP_MIN=$(( ( $(now) - LAST_OK ) / 60 ))
[ "$GAP_MIN" -gt 66 ] && log "GAP: no successful run for ${GAP_MIN} min (machine off, or revival was broken)."

alert() {  # $1 = summary. At most one DELIVERED alert/hour unless SC_REVIVE_ALERT_FORCE=1.
  local hook="${MATTERMOST_WEBHOOK_URL:-$(cat "$HOME/nim-watch/webhook" 2>/dev/null)}"
  if [ -z "$hook" ]; then log "ALERT (no webhook configured — set MATTERMOST_WEBHOOK_URL or ~/nim-watch/webhook): $1"; return 0; fi
  local last; last="$(cat "$STATE_DIR/last_alert" 2>/dev/null || echo 0)"
  if [ "${SC_REVIVE_ALERT_FORCE:-0}" != 1 ] && [ $(( $(now) - last )) -lt 3300 ]; then
    log "alert suppressed (1/hour rate limit): $1"; return 0; fi
  local payload; payload="$(python3 -c 'import json,sys; print(json.dumps({"text": sys.argv[1]}))' "[sc-revive] $(date -u +%FT%TZ) $1")"
  if curl -s -m 10 -X POST -H 'Content-Type: application/json' -d "$payload" "$hook" >/dev/null 2>&1; then
    echo "$(now)" > "$STATE_DIR/last_alert"; log "ALERT sent: $1"
  else log "ALERT webhook post FAILED: $1"; fi
}

# ── Self-heal: whichever trigger fired re-arms the other one ─────────────────
selfheal() {
  if command -v systemctl >/dev/null 2>&1 && [ -f "$HOME/.config/systemd/user/sc-revive.timer" ]; then
    systemctl --user is-enabled sc-revive.timer >/dev/null 2>&1 || { log "timer not enabled: re-enabling"; systemctl --user enable --now sc-revive.timer >/dev/null 2>&1 || log "FAILED to re-enable timer"; }
    systemctl --user is-active sc-revive.timer >/dev/null 2>&1 || { log "timer not active: starting"; systemctl --user start sc-revive.timer >/dev/null 2>&1 || log "FAILED to start timer"; }
  fi
  local line; line="$(cron_line)"
  if command -v crontab >/dev/null 2>&1; then
    local n; n="$(crontab -l 2>/dev/null | grep -v '^#' | grep -c -F -e 'revive/boot.sh' -e 'sc-revive.sh cron')"
    if [ "${n:-0}" != 1 ] || ! crontab -l 2>/dev/null | grep -Fqx -- "$line"; then   # not exactly one canonical line
      # Replace ANY stale/variant sc-revive line with the canonical one: this can never append duplicates.
      log "cron line missing or stale: restoring one canonical line"
      crontab -l 2>/dev/null | grep -v -F -e 'sc-revive.sh cron' -e 'revive/boot.sh' | { cat; echo "$line"; } | crontab - 2>/dev/null || log "FAILED to restore cron line"
    fi
  fi
}
selfheal

# ── Prompt + mode ────────────────────────────────────────────────────────────
if [ "$SMOKE" = 1 ]; then
  PROMPT='Reply with exactly the word OK and nothing else.'; BUDGET_MIN="${SC_REVIVE_BUDGET_MIN:-3}"; NAME_ARGS=(--no-session)
else
  [ -r "$KIT_DIR/BRIEF.md" ] || { log "BRIEF.md missing"; exit 2; }
  PROMPT="$(cat "$KIT_DIR/BRIEF.md")"   # bash substitution, not sed: no delimiter/escape hazards in paths
  PROMPT="${PROMPT//'{{TS}}'/$TIMESTAMP}"; PROMPT="${PROMPT//'{{BUDGET}}'/$BUDGET_MIN}"; PROMPT="${PROMPT//'{{REPO}}'/$WORK_REPO}"
  NAME_ARGS=(-n "revive $TIMESTAMP")
fi
case "$BUDGET_MIN" in ''|*[!0-9]*) BUDGET_MIN=50;; esac
[ "$BUDGET_MIN" -le 52 ] || { log "budget clamped to 52 min (systemd backstop is 58)"; BUDGET_MIN=52; }

cd "$WORK_REPO" 2>/dev/null || { log "cannot cd to $WORK_REPO"; exit 2; }
touch "$STATE_DIR/.run_start"
HEAD_BEFORE="$(git rev-parse HEAD 2>/dev/null || echo none)"
RUNS=$(( $(hb_get total_runs) + 1 ))

# ── Candidate chain: least-environment-dependent provider first ──────────────
RESULT=failed; RC=1; ELAPSED=0; USED=none; TRIED=""
DEADLINE=$(( $(now) + BUDGET_MIN * 60 ))      # ONE wall-clock budget shared by every candidate
SMOKE_DONE=0
while IFS='|' read -r BIN PROVIDER MODEL NOTE; do
  case "$BIN" in ''|'#'*) continue;; esac
  # B31: SMOKE uses dedicated first line (small model); non-SMOKE skips it
  if [ "$SMOKE" = 1 ]; then
    [ "$SMOKE_DONE" = 1 ] && break
    SMOKE_DONE=1
  else
    [ "$NOTE" = "smoke probe, fast+cheap, SC_REVIVE_SMOKE only" ] && continue
  fi
  command -v "$BIN" >/dev/null 2>&1 || { log "skip $BIN (binary missing)"; continue; }
  LEFT=$(( DEADLINE - $(now) ))
  [ "$LEFT" -ge 60 ] || { log "no budget left for another candidate"; break; }
  [ "$SMOKE" = 1 ] && MODEL="${MODEL%:*}"     # smoke: plain thinking level
  log "candidate: $BIN --provider $PROVIDER --model $MODEL  [$NOTE] budget_left=${LEFT}s"
  T0="$(now)"
  # timeout is backgrounded so a STOP file appearing mid-run can end it immediately.
  timeout --kill-after=60s "$LEFT" "$BIN" -p "$PROMPT" \
      --provider "$PROVIDER" --model "$MODEL" "${NAME_ARGS[@]}" 9>&- < /dev/null >> "$LOG" 2>&1 &   # 9>&- : children never inherit the lock
  TPID=$!
  while kill -0 "$TPID" 2>/dev/null; do
    if [ -e "$STOP_FILE" ]; then log "STOP appeared mid-run: terminating the agent now"; RESULT=stopped_by_operator; killtree "$TPID" TERM; fi
    sleep 15
  done
  wait "$TPID"; RC=$?
  ELAPSED=$(( $(now) - T0 )); USED="$BIN|$PROVIDER|$MODEL"; TRIED="$TRIED $PROVIDER"
  log "candidate finished rc=$RC elapsed=${ELAPSED}s"
  if [ "$RESULT" = stopped_by_operator ]; then sleep 5; killtree "$TPID" KILL; break; fi   # operator stop beats everything
  [ "$RC" = 0 ] && { RESULT=ok; break; }
  # Fast-fail or slow plain failure: next candidate gets what is left of the budget.
  # Timed out / killed: the budget is gone, stop here.
  if [ "$RC" = 124 ] || [ "$RC" = 137 ]; then break; fi
done < "$MODELS"
[ -n "$TRIED" ] || log "no usable candidate at all (binaries missing or models.conf empty)"

# ── Progress: did the run change the repo or the ledger? ─────────────────────
HEAD_AFTER="$(git rev-parse HEAD 2>/dev/null || echo none)"
PROGRESS=false
if [ "$HEAD_AFTER" != "$HEAD_BEFORE" ] || [ "$STATE_FILE" -nt "$STATE_DIR/.run_start" ]; then PROGRESS=true; fi

# ── Bookkeeping + alerts ─────────────────────────────────────────────────────
if [ "$RESULT" = stopped_by_operator ]; then     # an operator stop is not a failure: no streak, no alert
  ledger "{\"ts\":\"$(date -u +%FT%TZ)\",\"trigger\":\"$TRIGGER\",\"result\":\"stopped_by_operator\",\"rc\":$RC,\"elapsed_s\":$ELAPSED,\"log\":\"$LOG\"}"
  log "RESULT=stopped_by_operator (operator stop honored mid-run)"; exit 0
fi
FAILS="$(( $(hb_get consecutive_fail) + 1 ))"; NOP=0
if [ "$RESULT" = ok ]; then
  FAILS=0; NOP="$(( $(hb_get consecutive_noprogress) + 1 ))"
  if [ "$PROGRESS" = true ] || [ "$SMOKE" = 1 ]; then NOP=0; fi
fi
hb_set total_runs "$RUNS" consecutive_fail "$FAILS" consecutive_noprogress "$NOP" last_result "\"$RESULT\"" \
       last_used "\"$USED\"" last_rc "$RC" last_elapsed_s "$ELAPSED" last_progress "$PROGRESS" last_gap_min "$GAP_MIN"
[ "$RESULT" = ok ] && hb_set total_ok "$(( $(hb_get total_ok) + 1 ))" last_ok "$(now)"
ledger "{\"ts\":\"$(date -u +%FT%TZ)\",\"trigger\":\"$TRIGGER\",\"smoke\":$SMOKE,\"result\":\"$RESULT\",\"rc\":$RC,\"elapsed_s\":$ELAPSED,\"progress\":$PROGRESS,\"used\":\"$USED\",\"gap_min\":$GAP_MIN,\"fail_streak\":$FAILS,\"noprogress_streak\":$NOP,\"log\":\"$LOG\"}"
log "RESULT=$RESULT rc=$RC progress=$PROGRESS used=$USED gap_min=$GAP_MIN fail_streak=$FAILS noprogress_streak=$NOP"

[ "$GAP_MIN" -gt 66 ] && alert "REVIVAL GAP: no successful run for ${GAP_MIN} min. Resuming now (run $RUNS)."
[ "$RESULT" != ok ] && alert "run FAILED rc=$RC after ${ELAPSED}s using $USED (fail streak $FAILS). Candidates tried:$TRIED. Log: $LOG"
[ "$RESULT" = ok ] && [ "$NOP" -ge 3 ] && [ $(( NOP % 3 )) -eq 0 ] && alert "NO PROGRESS: $NOP consecutive runs completed without changing the repo (using $USED)."
[ "$RESULT" = ok ] || exit 1
exit 0
