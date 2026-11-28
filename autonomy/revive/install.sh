#!/usr/bin/env bash
# install.sh — install or REPAIR the hourly revival. Idempotent; safe to re-run anytime.
# Order matters: the integrity manifest must exist BEFORE the smoke test goes through boot.sh.
#
# Relocation knobs (env) — every install target is overridable so a relocated copy (the
# generated skill/, a test fixture, a fresh machine) never touches the live installation:
#   SC_REVIVE_STATE      runtime state dir       (default ~/.local/share/sc-revive)
#   SC_REVIVE_STOP_FILE  operator stop file      (default ~/.pi/agent/STOP)
#   SC_REVIVE_WORK_REPO  repo the agent works in (default this repo, $REPO)
#   SC_REVIVE_NO_SYSTEMD=1   skip units, timer, cron and the systemd smoke test (offline/relocated installs)
#   SC_REVIVE_ISOLATED=1     point the smoke test at a throwaway state dir (never the live ledger)
# Flags:
#   --dry-run   render into a temp dir + print the cron line, touch nothing, exit 0
#               (proves a relocated kit renders correctly without a systemd/coreutils side effect)
set -uo pipefail
KIT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; REPO="$(cd "$KIT_DIR/../.." && pwd)"
UNIT_DIR="$HOME/.config/systemd/user"; CFG="$HOME/.config/sc-revive"; ENV_FILE="$CFG/env"
STATE_DIR="${SC_REVIVE_STATE:-$HOME/.local/share/sc-revive}"
STOP_FILE="${SC_REVIVE_STOP_FILE:-$HOME/.pi/agent/STOP}"
WORK_REPO="${SC_REVIVE_WORK_REPO:-$REPO}"
NO_SYSTEMD="${SC_REVIVE_NO_SYSTEMD:-0}"; ISOLATED="${SC_REVIVE_ISOLATED:-0}"
DRY_RUN=0
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    '') ;;
    *) echo "install.sh: unknown argument: $arg (only --dry-run is accepted)" >&2; exit 2 ;;
  esac
done
# Where units land: a temp dir for --dry-run (nothing installed), $UNIT_DIR otherwise.
# B38 (incident 2026-11-28): live config may only be installed from the MAIN checkout. A linked git worktree
# (a lane) may render with --dry-run or SC_REVIVE_NO_SYSTEMD=1, nothing else. Refuse loudly otherwise.
_kit_gitdir="$(git -C "$KIT_DIR" rev-parse --absolute-git-dir 2>/dev/null || true)"
_kit_common="$(git -C "$KIT_DIR" rev-parse --path-format=absolute --git-common-dir 2>/dev/null || true)"
if [ -n "$_kit_gitdir" ] && [ -n "$_kit_common" ] && [ "$_kit_gitdir" != "$_kit_common" ] && [ "$DRY_RUN" != 1 ] && [ "$NO_SYSTEMD" != 1 ]; then
  echo "REFUSED (B38): $KIT_DIR is a linked git worktree. Live config is installed only from the main checkout;" >&2
  echo "            use --dry-run or SC_REVIVE_NO_SYSTEMD=1 from a lane. Nothing was touched." >&2; exit 3
fi
RENDER_DIR="$UNIT_DIR"; [ "$DRY_RUN" = 1 ] && RENDER_DIR="$(mktemp -d)"

echo "== 1. validate scripts =="
bash -n "$KIT_DIR/sc-revive.sh" && bash -n "$KIT_DIR/status.sh" && bash -n "$KIT_DIR/boot.sh" && bash -n "$0" && echo "   syntax OK" || { echo "   SYNTAX ERROR — aborting"; exit 1; }

echo "== 2. render + install units (repo path: $REPO, work repo: $WORK_REPO) =="
# Where units land: a temp dir for --dry-run and for SC_REVIVE_NO_SYSTEMD (nothing installed),
# $UNIT_DIR otherwise.
if [ "$DRY_RUN" = 1 ] || [ "$NO_SYSTEMD" = 1 ]; then RENDER_DIR="$(mktemp -d)"; else mkdir -p "$UNIT_DIR"; fi
for u in sc-revive.service sc-revive.timer; do sed "s|@@REPO@@|$REPO|g" "$KIT_DIR/$u" > "$RENDER_DIR/$u"; done
sed "s|@@REPO@@|$REPO|g" "$KIT_DIR/boot.sh" > "$RENDER_DIR/boot.sh"; chmod 700 "$RENDER_DIR/boot.sh"
systemd-analyze --user verify "$RENDER_DIR/sc-revive.service" "$RENDER_DIR/sc-revive.timer" 2>&1 | grep -v '^$' | head -6 || true
if [ "$DRY_RUN" = 1 ]; then
  echo "   DRY RUN: rendered into $RENDER_DIR — nothing installed, no daemon-reload, no enable --now"
elif [ "$NO_SYSTEMD" = 1 ]; then
  echo "   SC_REVIVE_NO_SYSTEMD=1: units rendered in $RENDER_DIR only — nothing written to $UNIT_DIR, no daemon-reload, no enable --now"
else
  cp "$RENDER_DIR/sc-revive.service" "$RENDER_DIR/sc-revive.timer" "$UNIT_DIR/"
  systemctl --user daemon-reload && systemctl --user enable --now sc-revive.timer >/dev/null 2>&1 && echo "   timer enabled + started" || { echo "   FAILED to enable timer"; exit 1; }
fi
# The boot gate itself is config, not a unit: it is installed on every non-dry-run path (an
# installed manifest without a boot gate could never be verified).
if [ "$DRY_RUN" = 1 ]; then
  echo "   DRY RUN: boot gate not installed (rendered copy: $RENDER_DIR/boot.sh)"
else
  mkdir -p "$CFG"
  sed "s|@@REPO@@|$REPO|g" "$KIT_DIR/boot.sh" > "$CFG/boot.sh"; chmod 700 "$CFG/boot.sh"
  echo "   boot gate: $CFG/boot.sh"
fi

echo "== 3. integrity manifest + stable tag =="
# The manifest must be relocatable: it records the kit's path relative to the repo root (kit_rel),
# derived from git itself, so boot.sh verifies revive-stable:<kit_rel>/<file> instead of assuming
# the kit always lives at autonomy/revive/ (relocated installs, generated skill/, nested repos).
KIT_REL="$(cd "$REPO" && git ls-files --full-name -- "$KIT_DIR/sc-revive.sh" 2>/dev/null)"
KIT_REL="${KIT_REL%/*}"
if [ -z "$KIT_REL" ]; then KIT_REL="${KIT_DIR#"$REPO"/}"; [ "$KIT_REL" = "$KIT_DIR" ] && KIT_REL="."; fi
if [ "$DRY_RUN" = 1 ]; then
  echo "   DRY RUN: would write kit_rel $KIT_REL + 8 hashes from tag revive-stable"
  echo "   SKIPPED (dry run): tag move, manifest, crontab, credentials, smoke test"
  echo
  echo "== cron line (dry run — NOT installed) =="
  "$KIT_DIR/sc-revive.sh" --cron-line
  echo
  echo "dry run complete — nothing installed, nothing changed."
  exit 0
fi
mkdir -p "$STATE_DIR/logs" "$CFG"
# 'Verified good' is the git tag revive-stable. It moves only when the kit is committed (clean), so
# boot.sh can always revert a corrupted or unvalidated kit to content that passed this install.
if ! git -C "$REPO" rev-parse -q --verify HEAD >/dev/null 2>&1; then
  echo "uninitialized" > "$CFG/manifest.sha256"
  echo "   repo has no commits: manifest UNINITIALIZED (integrity gate skips until the first commit + install)"
else
if [ -n "$(git -C "$REPO" status --porcelain -- "$KIT_REL" 2>/dev/null)" ]; then
  echo "   NOTE: $KIT_REL has uncommitted changes: tag NOT moved (boot.sh will revert them at next run)"
else
  git -C "$REPO" tag -f revive-stable >/dev/null 2>&1 && echo "   tag revive-stable -> $(git -C "$REPO" rev-parse --short HEAD)"
fi
git -C "$REPO" rev-parse -q --verify revive-stable >/dev/null 2>&1 || git -C "$REPO" tag -f revive-stable >/dev/null 2>&1
printf 'kit_rel %s\n' "$KIT_REL" > "$CFG/manifest.sha256"
for f in sc-revive.sh status.sh install.sh models.conf BRIEF.md boot.sh sc-revive.service sc-revive.timer; do
  h="$(git -C "$REPO" show "revive-stable:$KIT_REL/$f" 2>/dev/null | sha256sum | cut -d' ' -f1)"
  [ -n "$h" ] && printf '%s  %s\n' "$h" "$f" >> "$CFG/manifest.sha256" || echo "   WARNING: empty hash for $f (tag path mismatch?)"
done
fi
echo "   kit_rel: $KIT_REL"
echo "   manifest: $(grep -cE '^[0-9a-f]{64}  ' "$CFG/manifest.sha256") files hashed from tag content"

echo "== 4. cron (second, independent hourly trigger) =="
LINE="$($KIT_DIR/sc-revive.sh --cron-line)"   # defined once, inside the runner
if [ "$NO_SYSTEMD" = 1 ]; then
  echo "   SKIPPED (SC_REVIVE_NO_SYSTEMD=1): crontab left untouched"
else
  if command -v crontab >/dev/null 2>&1; then
    if crontab -l 2>/dev/null | grep -Fqx -- "$LINE"; then echo "   cron line already present"
    else (crontab -l 2>/dev/null | grep -v -F -e 'sc-revive.sh cron' -e 'revive/boot.sh'; echo "# sc-revive: second independent hourly trigger (flock-deduped with sc-revive.timer)"; echo "$LINE") | crontab - && echo "   cron line installed"; fi
  else echo "   WARNING: crontab unavailable — timer-only"; fi
fi

echo "== 5. provider credentials for the systemd environment =="
# Shell exports (NVIDIA_NIM_API_KEY, OPENROUTER_API_KEY) do not exist under systemd; capture them once.
touch "$ENV_FILE"; chmod 600 "$ENV_FILE"
for v in NVIDIA_NIM_API_KEY OPENROUTER_API_KEY; do
  if [ -n "${!v:-}" ]; then grep -q "^$v=" "$ENV_FILE" || echo "$v=${!v}" >> "$ENV_FILE"; echo "   $v: captured from this shell"
  elif grep -q "^$v=" "$ENV_FILE"; then echo "   $v: already in $ENV_FILE"
  else echo "   NOTE: $v not set here — nvidia-nim/openrouter candidates and nim-* subagents will not resolve under systemd"; fi
done

echo "== 6. smoke test under the REAL systemd environment, through the boot gate =="
if [ "$NO_SYSTEMD" = 1 ]; then
  echo "   SKIPPED (SC_REVIVE_NO_SYSTEMD=1): no systemd smoke run"
else
  # SC_REVIVE_ISOLATED=1 keeps the smoke run's ledger/lock/heartbeat in a throwaway dir — a smoke
  # test must never write to the live state dir (that bug wrote a non-JSON line into runs.jsonl).
  SMOKE_ENV=(-p Environment=SC_REVIVE_SMOKE=1 -p "EnvironmentFile=-$ENV_FILE")
  if [ "$ISOLATED" = 1 ]; then
    SMOKE_DIR="$(mktemp -d)"; mkdir -p "$SMOKE_DIR/state"
    SMOKE_ENV+=(-p "Environment=SC_REVIVE_STATE=$SMOKE_DIR/state" -p "Environment=SC_REVIVE_STOP_FILE=$SMOKE_DIR/STOP")
    echo "   isolated smoke state: $SMOKE_DIR/state (live $STATE_DIR untouched)"
  fi
  SMOKE_ENV+=(-p "Environment=SC_REVIVE_WORK_REPO=$WORK_REPO")
  systemd-run --user --quiet --wait --collect \
    "${SMOKE_ENV[@]}" \
    -p RuntimeMaxSec=6min -p KillMode=control-group --working-directory="$WORK_REPO" \
    "$CFG/boot.sh" "$KIT_DIR" "$WORK_REPO" manual
  SMOKE_RC=$?
  echo "   smoke rc=$SMOKE_RC (0 = boot gate + binary+provider+auth+network proven under systemd)"
  [ "${ISOLATED:-0}" = 1 ] && rm -rf "$SMOKE_DIR"
fi

echo "== 7. status =="
"$KIT_DIR/status.sh"; exit 0