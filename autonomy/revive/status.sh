#!/usr/bin/env bash
# status.sh — one screen of truth about the hourly revival. Exit 1 if unhealthy.
export PATH="$HOME/.local/bin:$HOME/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
STATE_DIR="${SC_REVIVE_STATE:-$HOME/.local/share/sc-revive}"
STOP_FILE="${SC_REVIVE_STOP_FILE:-$HOME/.pi/agent/STOP}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
METRICS_PY="$(realpath "$SCRIPT_DIR/../metrics.py")"
UNHEALTHY=0
bad() { UNHEALTHY=1; echo "  !! $*"; }

echo "sc-revive status  ($(date -Is))"
if [ -e "$STOP_FILE" ]; then bad "STOP file present ($STOP_FILE) — revival halted by operator"; else echo "  operator STOP:    absent (running permitted)"; fi
EN="$(systemctl --user is-enabled sc-revive.timer 2>&1)"; AC="$(systemctl --user is-active sc-revive.timer 2>&1)"
echo "  timer:            enabled=$EN active=$AC next=$(systemctl --user show sc-revive.timer -p NextElapseUSecRealtime --value 2>/dev/null) last_trigger=$(systemctl --user show sc-revive.timer -p LastTriggerUSec --value 2>/dev/null)"
[ "$EN" = enabled ] || bad "timer not enabled"; [ "$AC" = active ] || bad "timer not active"
if pgrep -x cron >/dev/null 2>&1 || pgrep -x crond >/dev/null 2>&1; then C=running; else C=NOT-RUNNING; bad "cron daemon not running (timer-only)"; fi
CN="$(crontab -l 2>/dev/null | grep -v '^#' | grep -c -F -e 'revive/boot.sh' -e 'sc-revive.sh cron')"; echo "  cron:             daemon=$C line_present=$CN"; [ "$CN" -ge 1 ] || bad "cron line missing"

# ── Computed metrics (via metrics.py) ────────────────────────────────────────
if [ -x "$METRICS_PY" ]; then
    python3 "$METRICS_PY" --format json 2>/dev/null | python3 -c '
import json, sys
try:
    m = json.load(sys.stdin)
    for key in [
        "revival_coverage_24h",
        "revival_fail_streak",
        "hours_since_progress",
        "runs_with_progress_ratio_7d",
        "goal_metrics_defined",
        "mdd_supervisor_cycle_success_24h",
        "alert_path_healthy"
    ]:
        v = m.get(key, {})
        val = v.get("value", "unmeasured")
        detail = v.get("detail", "")
        print(f"  {key}: {val}  ({detail})")
except Exception as e:
    print(f"  metrics: failed to compute ({e})")
'
else
    echo "  metrics: metrics.py not found or not executable"
fi

# ── Legacy heartbeat display (kept for compatibility) ──────────────────────────
python3 - "$STATE_DIR/runs.jsonl" "$STATE_DIR/heartbeat" <<'PY'
import json, sys, time, os
led, hb = sys.argv[1], sys.argv[2]
try: d = json.load(open(hb))
except Exception: d = {}
age = int((time.time() - float(d.get("last_ok", 0))) // 60) if d.get("last_ok") else None
print(f"  heartbeat:        runs={d.get('total_runs', 0)} ok={d.get('total_ok', 0)} fail_streak={d.get('consecutive_fail', 0)} "
      f"noprogress_streak={d.get('consecutive_noprogress', 0)} last_ok_age_min={age}")
try:
    lines = open(led).read().strip().splitlines()[-6:]
except Exception: lines = []
print("  last runs:")
for l in lines:
    try: r = json.loads(l)
    except Exception: continue
    print(f"    {r.get('ts','')[11:19]} {r.get('trigger','?'):6} {r.get('result','?'):21} rc={r.get('rc','-')} {r.get('elapsed_s','-'):>5}s progress={str(r.get('progress','-')):5} {r.get('used','')}")
if d.get("consecutive_fail", 0) >= 2: print("  !! failure streak >= 2")
PY
la="$STATE_DIR/last_alert"; [ -f "$la" ] && echo "  last alert:       $(date -d @"$(cat "$la")" -Is)"
[ "$UNHEALTHY" = 0 ] && echo "  HEALTHY" || { echo "  UNHEALTHY — run autonomy/revive/install.sh"; exit 1; }
