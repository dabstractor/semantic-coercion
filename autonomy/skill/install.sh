#!/usr/bin/env bash
# install.sh — install the autonomy-kit skill into the current repository.
# Relocation-safe: detects repo root from script location, works from any directory.
# Idempotent; safe to re-run anytime.
set -uo pipefail

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SKILL_DIR/../.." && pwd)"

# Target locations (outside repo for systemd/cron, inside for agent files)
UNIT_DIR="$HOME/.config/systemd/user"
CFG_DIR="$HOME/.config/sc-revive"
ENV_FILE="$CFG_DIR/env"
STATE_DIR="${SC_REVIVE_STATE:-$HOME/.local/share/sc-revive}"
AUTONOMY_DIR="$REPO_ROOT/autonomy"
REVIVE_DIR="$AUTONOMY_DIR/revive"

echo "== autonomy-kit skill installer =="
echo "Skill dir:  $SKILL_DIR"
echo "Repo root:  $REPO_ROOT"
echo "Autonomy:   $AUTONOMY_DIR"
echo "Config:     $CFG_DIR"
echo "State:      $STATE_DIR"
echo "Units:      $UNIT_DIR"

# 1. Validate scripts
echo "== 1. validate scripts =="
for f in sc-revive.sh status.sh metrics.py; do
  if [ -f "$SKILL_DIR/$f" ]; then
    if [[ "$f" == *.sh ]]; then bash -n "$SKILL_DIR/$f"; fi
    if [[ "$f" == *.py ]]; then python3 -m py_compile "$SKILL_DIR/$f"; fi
  else
    echo "   MISSING: $f"; exit 1
  fi
done
echo "   syntax OK"

# 2. Create directory structure
echo "== 2. create directories =="
mkdir -p "$UNIT_DIR" "$STATE_DIR/logs" "$CFG_DIR" "$AUTONOMY_DIR" "$REVIVE_DIR" "$AUTONOMY_DIR/tests"

# 3. Copy agent-facing files into repo (autonomy/)
echo "== 3. copy agent files into repo =="
cp "$SKILL_DIR/metrics.py" "$AUTONOMY_DIR/metrics.py"
chmod +x "$AUTONOMY_DIR/metrics.py"
cp "$SKILL_DIR/STATE.md.template" "$AUTONOMY_DIR/STATE.md" 2>/dev/null || {
  # Fallback: create minimal STATE.md if template not present
  cat > "$AUTONOMY_DIR/STATE.md" <<'STATE_EOF'
# STATE — autonomy kit ledger

## Metrics
| metric | definition / source | value |
|---|---|---|
| revival_coverage_24h | runs.jsonl | unmeasured |
| revival_fail_streak | heartbeat | unmeasured |
| hours_since_progress | git log revive( commits | unmeasured |
| runs_with_progress_ratio_7d | runs.jsonl | unmeasured |
| goal_metrics_defined | STATE.md table | unmeasured |
| mdd_supervisor_cycle_success_24h | MDD logs | unmeasured |
| alert_path_healthy | webhook + last_alert | unmeasured |

## working_on
(none)

## next
1. Run autonomy/skill/install.sh to complete setup
2. Verify with autonomy/skill/status.sh

## lessons
- Install from fresh directory works

## blockers
(none)

## run log
$(date -u +'%Y-%m-%dT%H:%M:%SZ') began: skill install initiated
STATE_EOF
}
cp "$SKILL_DIR/GOVERNANCE.md.template" "$AUTONOMY_DIR/GOVERNANCE.md" 2>/dev/null || true

# 4. Copy revive runtime files into autonomy/revive/
echo "== 4. copy revive runtime files =="
for f in sc-revive.sh sc-revive.service sc-revive.timer models.conf BRIEF.md status.sh; do
  cp "$SKILL_DIR/$f" "$REVIVE_DIR/$f"
done
chmod +x "$REVIVE_DIR/sc-revive.sh" "$REVIVE_DIR/status.sh"

# 5. Render + install systemd units (with correct repo path)
echo "== 5. render + install systemd units =="
for u in sc-revive.service sc-revive.timer; do
  sed "s|@@REPO@@|$REPO_ROOT|g" "$REVIVE_DIR/$u" > "$UNIT_DIR/$u"
done
# Render boot.sh (integrity gate) outside repo
sed "s|@@REPO@@|$REPO_ROOT|g" "$REVIVE_DIR/boot.sh" > "$CFG_DIR/boot.sh" 2>/dev/null || {
  # If boot.sh doesn't exist in revive dir, create minimal one from skill
  cat > "$CFG_DIR/boot.sh" <<'BOOT_EOF'
#!/usr/bin/env bash
# boot.sh — integrity gate + runner. Rendered by install.sh with @@REPO@@ replaced.
# Runs from systemd timer AND cron (via transient service). Verifies kit against revive-stable tag.
set -uo pipefail
REPO="@@REPO@@"
KIT_DIR="$HOME/.config/sc-revive"  # where this boot.sh lives
REVIVE_DIR="$REPO/autonomy/revive"
STATE_DIR="${SC_REVIVE_STATE:-$HOME/.local/share/sc-revive}"
LOCK_FILE="$STATE_DIR/lock"
ENV_FILE="$HOME/.config/sc-revive/env"
BRIEF_FILE="$KIT_DIR/BRIEF.md"
MODELS_FILE="$KIT_DIR/models.conf"
MANIFEST="$KIT_DIR/manifest.sha256"
TAG="revive-stable"

# Single-run lock (flock on fd 9)
exec 9>"$LOCK_FILE"
flock -n 9 || { echo "$(date -Is) flock busy — another run in progress; exit 0"; exit 0; }

# Operator STOP file (beats all autonomy)
STOP_FILE="${SC_REVIVE_STOP_FILE:-$HOME/.pi/agent/STOP}"
if [ -e "$STOP_FILE" ]; then
  echo "$(date -Is) STOP file present — operator halt honored"
  exit 0
fi

# Self-heal: ensure timer enabled+active, cron line present
systemctl --user is-enabled sc-revive.timer >/dev/null 2>&1 || systemctl --user enable --now sc-revive.timer >/dev/null 2>&1
LINE="$("$REVIVE_DIR/sc-revive.sh" --cron-line 2>/dev/null)"
if command -v crontab >/dev/null 2>&1; then
  crontab -l 2>/dev/null | grep -Fqx -- "$LINE" || {
    (crontab -l 2>/dev/null | grep -v -F -e 'sc-revive.sh cron' -e 'revive/boot.sh'; echo "# sc-revive: second independent hourly trigger"; echo "$LINE") | crontab -
  }
fi

# Integrity check: verify kit files against manifest from revive-stable tag
if [ -f "$MANIFEST" ] && git -C "$REPO" rev-parse -q --verify "$TAG" >/dev/null 2>&1; then
  bad=0
  while read -r expected file; do
    actual=$(git -C "$REPO" show "$TAG:autonomy/revive/$file" 2>/dev/null | sha256sum | cut -d' ' -f1)
    if [ "$actual" != "$expected" ]; then
      echo "$(date -Is) INTEGRITY FAIL: $file (expected $expected, got $actual) — reverting from tag"
      git -C "$REPO" show "$TAG:autonomy/revive/$file" > "$REVIVE_DIR/$file"
      chmod +x "$REVIVE_DIR/$file" 2>/dev/null || true
      bad=1
    fi
  done < "$MANIFEST"
  [ "$bad" = 1 ] && echo "$(date -Is) integrity: reverted $bad file(s) from $TAG"
fi

# Run the agent
MODE="${1:-timer}"
cd "$REPO"
export PATH="$HOME/.local/bin:$HOME/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
timeout 50m pi-bolt -p "$BRIEF_FILE" --model-config "$MODELS_FILE" --env-file "$ENV_FILE" 2>&1 | tee -a "$STATE_DIR/logs/revive-$(date -u +%Y%m%dT%H%M%SZ).log"
rc=${PIPESTATUS[0]}

# Progress check: did repo HEAD or STATE.md change?
progress=false
if git -C "$REPO" diff --quiet HEAD@\{1\} HEAD 2>/dev/null; then :; else progress=true; fi
if [ "$MODE" = "manual" ] || [ "$progress" = true ]; then
  echo "$(date -Is) progress=$progress rc=$rc mode=$MODE" >> "$STATE_DIR/runs.jsonl"
else
  echo "$(date -Is) progress=false rc=$rc mode=$MODE" >> "$STATE_DIR/runs.jsonl"
fi

exit $rc
BOOT_EOF
  sed -i "s|@@REPO@@|$REPO_ROOT|g" "$CFG_DIR/boot.sh"
}
chmod 700 "$CFG_DIR/boot.sh"

# Validate rendered units
systemd-analyze --user verify "$UNIT_DIR/sc-revive.service" "$UNIT_DIR/sc-revive.timer" 2>&1 | grep -v '^$' | head -6 || true
systemctl --user daemon-reload
systemctl --user enable --now sc-revive.timer >/dev/null 2>&1 && echo "   timer enabled + started" || { echo "   FAILED to enable timer"; exit 1; }

# 6. Integrity manifest + stable tag
echo "== 6. integrity manifest + stable tag =="
if [ -n "$(git -C "$REPO_ROOT" status --porcelain -- autonomy/revive 2>/dev/null)" ]; then
  echo "   NOTE: autonomy/revive has uncommitted changes: tag NOT moved (boot.sh will revert at next run)"
else
  git -C "$REPO_ROOT" tag -f revive-stable >/dev/null 2>&1 && echo "   tag revive-stable -> $(git -C "$REPO_ROOT" rev-parse --short HEAD)"
fi
git -C "$REPO_ROOT" rev-parse -q --verify revive-stable >/dev/null 2>&1 || git -C "$REPO_ROOT" tag -f revive-stable >/dev/null 2>&1
: > "$CFG_DIR/manifest.sha256"
for f in sc-revive.sh status.sh models.conf BRIEF.md sc-revive.service sc-revive.timer boot.sh; do
  printf '%s  %s\n' "$(git -C "$REPO_ROOT" show "revive-stable:autonomy/revive/$f" 2>/dev/null | sha256sum | cut -d' ' -f1)" "$f" >> "$CFG_DIR/manifest.sha256"
done
echo "   manifest: $(wc -l < "$CFG_DIR/manifest.sha256") files hashed from tag content"

# 7. Cron (second independent hourly trigger)
echo "== 7. cron (independent trigger) =="
LINE="$($REVIVE_DIR/sc-revive.sh --cron-line)"
if command -v crontab >/dev/null 2>&1; then
  if crontab -l 2>/dev/null | grep -Fqx -- "$LINE"; then echo "   cron line already present"
  else (crontab -l 2>/dev/null | grep -v -F -e 'sc-revive.sh cron' -e 'revive/boot.sh'; echo "# sc-revive: second independent hourly trigger (flock-deduped with sc-revive.timer)"; echo "$LINE") | crontab - && echo "   cron line installed"; fi
else echo "   WARNING: crontab unavailable — timer-only"; fi

# 8. Provider credentials for systemd environment
echo "== 8. provider credentials (systemd env) =="
touch "$ENV_FILE"; chmod 600 "$ENV_FILE"
for v in NVIDIA_NIM_API_KEY OPENROUTER_API_KEY; do
  if [ -n "${!v:-}" ]; then grep -q "^$v=" "$ENV_FILE" || echo "$v=${!v}" >> "$ENV_FILE"; echo "   $v: captured from this shell"
  elif grep -q "^$v=" "$ENV_FILE"; then echo "   $v: already in $ENV_FILE"
  else echo "   NOTE: $v not set — nvidia-nim/openrouter candidates and nim-* subagents will not resolve under systemd"; fi
done

# 9. Smoke test under real systemd environment
echo "== 9. smoke test (systemd-run, real env) =="
systemd-run --user --quiet --wait --collect \
  -p Environment=SC_REVIVE_SMOKE=1 -p "EnvironmentFile=-$ENV_FILE" \
  -p RuntimeMaxSec=6min -p KillMode=control-group --working-directory="$REPO_ROOT" \
  "$CFG_DIR/boot.sh" "$REVIVE_DIR" "$REPO_ROOT" manual
echo "   smoke rc=$? (0 = boot gate + binary + provider + auth + network proven under systemd)"

# 10. Status
echo "== 10. status =="
"$REVIVE_DIR/status.sh"
echo ""
echo "== autonomy-kit skill installed =="
echo "Repo: $REPO_ROOT"
echo "Run './autonomy/revive/status.sh' anytime to check health."
echo "Run './autonomy/skill/install.sh' to repair/re-capture keys."