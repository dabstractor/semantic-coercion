#!/usr/bin/env bash
# install.sh — install or REPAIR the hourly revival. Idempotent; safe to re-run anytime.
set -uo pipefail
KIT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; REPO="$(cd "$KIT_DIR/../.." && pwd)"
UNIT_DIR="$HOME/.config/systemd/user"; ENV_FILE="$HOME/.config/sc-revive/env"
STATE_DIR="${SC_REVIVE_STATE:-$HOME/.local/share/sc-revive}"
echo "== 1. validate scripts =="
bash -n "$KIT_DIR/sc-revive.sh" && bash -n "$KIT_DIR/status.sh" && bash -n "$0" && echo "   syntax OK" || { echo "   SYNTAX ERROR — aborting"; exit 1; }

echo "== 2. render + install units (repo path: $REPO) =="
mkdir -p "$UNIT_DIR" "$STATE_DIR/logs" "$(dirname "$ENV_FILE")"
for u in sc-revive.service sc-revive.timer; do sed "s|@@REPO@@|$REPO|g" "$KIT_DIR/$u" > "$UNIT_DIR/$u"; done
systemd-analyze --user verify "$UNIT_DIR/sc-revive.service" "$UNIT_DIR/sc-revive.timer" 2>&1 | grep -v '^$' | head -6 || true
systemctl --user daemon-reload && systemctl --user enable --now sc-revive.timer >/dev/null 2>&1 && echo "   timer enabled + started" || { echo "   FAILED to enable timer"; exit 1; }

echo "== 3. cron (second, independent hourly trigger) =="
LINE="$($KIT_DIR/sc-revive.sh --cron-line)"   # defined once, inside the runner
if command -v crontab >/dev/null 2>&1; then
  if crontab -l 2>/dev/null | grep -Fqx -- "$LINE"; then echo "   cron line already present"
  else (crontab -l 2>/dev/null; echo "# sc-revive: second independent hourly trigger (flock-deduped with sc-revive.timer)"; echo "$LINE") | crontab - && echo "   cron line installed"; fi
else echo "   WARNING: crontab unavailable — timer-only"; fi

echo "== 4. provider credentials for the systemd environment =="
# Shell exports (NVIDIA_NIM_API_KEY, OPENROUTER_API_KEY) do not exist under systemd; capture them once.
touch "$ENV_FILE"; chmod 600 "$ENV_FILE"
for v in NVIDIA_NIM_API_KEY OPENROUTER_API_KEY; do
  if [ -n "${!v:-}" ]; then grep -q "^$v=" "$ENV_FILE" || echo "$v=${!v}" >> "$ENV_FILE"; echo "   $v: captured from this shell"
  elif grep -q "^$v=" "$ENV_FILE"; then echo "   $v: already in $ENV_FILE"
  else echo "   NOTE: $v not set here — nvidia-nim/openrouter candidates and nim-* subagents will not resolve under systemd"; fi
done

echo "== 5. smoke test under the REAL systemd environment =="
systemd-run --user --quiet --wait --collect \
  -p Environment=SC_REVIVE_SMOKE=1 -p "EnvironmentFile=-$ENV_FILE" \
  -p RuntimeMaxSec=6min -p KillMode=control-group --working-directory="$REPO" \
  "$KIT_DIR/sc-revive.sh" manual
echo "   smoke rc=$? (0 = binary+provider+auth+network proven under systemd)"

echo "== 6. status =="
"$KIT_DIR/status.sh"; exit 0
