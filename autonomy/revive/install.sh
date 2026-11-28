#!/usr/bin/env bash
# install.sh — install or REPAIR the hourly revival. Idempotent; safe to re-run anytime.
# Order matters: the integrity manifest must exist BEFORE the smoke test goes through boot.sh.
set -uo pipefail
KIT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; REPO="$(cd "$KIT_DIR/../.." && pwd)"
UNIT_DIR="$HOME/.config/systemd/user"; CFG="$HOME/.config/sc-revive"; ENV_FILE="$CFG/env"
STATE_DIR="${SC_REVIVE_STATE:-$HOME/.local/share/sc-revive}"
echo "== 1. validate scripts =="
bash -n "$KIT_DIR/sc-revive.sh" && bash -n "$KIT_DIR/status.sh" && bash -n "$KIT_DIR/boot.sh" && bash -n "$0" && echo "   syntax OK" || { echo "   SYNTAX ERROR — aborting"; exit 1; }

echo "== 2. render + install units (repo path: $REPO) =="
mkdir -p "$UNIT_DIR" "$STATE_DIR/logs" "$CFG"
for u in sc-revive.service sc-revive.timer; do sed "s|@@REPO@@|$REPO|g" "$KIT_DIR/$u" > "$UNIT_DIR/$u"; done
sed "s|@@REPO@@|$REPO|g" "$KIT_DIR/boot.sh" > "$CFG/boot.sh"; chmod 700 "$CFG/boot.sh"
systemd-analyze --user verify "$UNIT_DIR/sc-revive.service" "$UNIT_DIR/sc-revive.timer" 2>&1 | grep -v '^$' | head -6 || true
systemctl --user daemon-reload && systemctl --user enable --now sc-revive.timer >/dev/null 2>&1 && echo "   timer enabled + started" || { echo "   FAILED to enable timer"; exit 1; }

echo "== 3. integrity manifest + stable tag =="
# 'Verified good' is the git tag revive-stable. It moves only when the kit is committed (clean), so
# boot.sh can always revert a corrupted or unvalidated kit to content that passed this install.
if ! git -C "$REPO" rev-parse -q --verify HEAD >/dev/null 2>&1; then
  echo "uninitialized" > "$CFG/manifest.sha256"
  echo "   repo has no commits: manifest UNINITIALIZED (integrity gate skips until the first commit + install)"
else
if [ -n "$(git -C "$REPO" status --porcelain -- autonomy/revive 2>/dev/null)" ]; then
  echo "   NOTE: autonomy/revive has uncommitted changes: tag NOT moved (boot.sh will revert them at next run)"
else
  git -C "$REPO" tag -f revive-stable >/dev/null 2>&1 && echo "   tag revive-stable -> $(git -C "$REPO" rev-parse --short HEAD)"
fi
git -C "$REPO" rev-parse -q --verify revive-stable >/dev/null 2>&1 || git -C "$REPO" tag -f revive-stable >/dev/null 2>&1
: > "$CFG/manifest.sha256"
for f in sc-revive.sh status.sh install.sh models.conf BRIEF.md boot.sh sc-revive.service sc-revive.timer; do
  h="$(git -C "$REPO" show "revive-stable:autonomy/revive/$f" 2>/dev/null | sha256sum | cut -d' ' -f1)"
  [ -n "$h" ] && printf '%s  %s\n' "$h" "$f" >> "$CFG/manifest.sha256" || echo "   WARNING: empty hash for $f (tag path mismatch?)"
done
fi
echo "   manifest: $(wc -l < "$CFG/manifest.sha256") files hashed from tag content"

echo "== 4. cron (second, independent hourly trigger) =="
LINE="$($KIT_DIR/sc-revive.sh --cron-line)"   # defined once, inside the runner
if command -v crontab >/dev/null 2>&1; then
  if crontab -l 2>/dev/null | grep -Fqx -- "$LINE"; then echo "   cron line already present"
  else (crontab -l 2>/dev/null | grep -v -F -e 'sc-revive.sh cron' -e 'revive/boot.sh'; echo "# sc-revive: second independent hourly trigger (flock-deduped with sc-revive.timer)"; echo "$LINE") | crontab - && echo "   cron line installed"; fi
else echo "   WARNING: crontab unavailable — timer-only"; fi

echo "== 5. provider credentials for the systemd environment =="
# Shell exports (NVIDIA_NIM_API_KEY, OPENROUTER_API_KEY) do not exist under systemd; capture them once.
touch "$ENV_FILE"; chmod 600 "$ENV_FILE"
for v in NVIDIA_NIM_API_KEY OPENROUTER_API_KEY; do
  if [ -n "${!v:-}" ]; then grep -q "^$v=" "$ENV_FILE" || echo "$v=${!v}" >> "$ENV_FILE"; echo "   $v: captured from this shell"
  elif grep -q "^$v=" "$ENV_FILE"; then echo "   $v: already in $ENV_FILE"
  else echo "   NOTE: $v not set here — nvidia-nim/openrouter candidates and nim-* subagents will not resolve under systemd"; fi
done

echo "== 6. smoke test under the REAL systemd environment, through the boot gate =="
systemd-run --user --quiet --wait --collect \
  -p Environment=SC_REVIVE_SMOKE=1 -p "EnvironmentFile=-$ENV_FILE" \
  -p RuntimeMaxSec=6min -p KillMode=control-group --working-directory="$REPO" \
  "$CFG/boot.sh" "$KIT_DIR" "$REPO" manual
echo "   smoke rc=$? (0 = boot gate + binary+provider+auth+network proven under systemd)"

echo "== 7. status =="
"$KIT_DIR/status.sh"; exit 0
