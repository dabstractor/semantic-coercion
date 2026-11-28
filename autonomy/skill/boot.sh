#!/usr/bin/env bash
# boot.sh — integrity gate in front of the runner, on BOTH trigger paths.
# Lives OUTSIDE the repo (~/.config/sc-revive/boot.sh, rendered by install.sh) so a
# run that corrupts the kit cannot corrupt the thing that repairs it.
# "Verified good" = git tag revive-stable; install.sh moves the tag only after a clean,
# smoke-tested install of a committed kit. The manifest hashes the TAG's content, so
# any working-tree deviation — corrupted, half-edited, or edited-without-install — is
# reverted before the agent ever runs.
# Usage: boot.sh <kit_dir> <repo_dir> <timer|cron|manual>
set -uo pipefail
STOP_FILE="${SC_REVIVE_STOP_FILE:-$HOME/.pi/agent/STOP}"
if [ -e "$STOP_FILE" ]; then echo "$(date -u +%FT%TZ) [sc-revive:boot] STOP present: operator stop honored before the gate" >&2; exit 0; fi
K="$1"; REPO="$2"; shift 2
CFG="$HOME/.config/sc-revive"; M="$CFG/manifest.sha256"
# The kit's path relative to the repo root comes from the manifest (install.sh derives it with
# `git ls-files --full-name`), so a relocated kit restores from its own tag path, never a
# hardcoded autonomy/revive/.
say() { echo "$(date -u +%FT%TZ) [sc-revive:boot] $*" >&2; }
ok() { grep -q '^uninitialized' "$M" 2>/dev/null && return 0   # fresh repo, nothing committed yet: nothing to verify against
      bash -n "$K/sc-revive.sh" 2>/dev/null && bash -n "$K/status.sh" 2>/dev/null && bash -n "$K/boot.sh" 2>/dev/null \
        && [ -r "$K/BRIEF.md" ] && [ -r "$K/models.conf" ] && [ -r "$M" ] \
        && (cd "$K" && sha256sum -c --quiet "$M" >/dev/null 2>&1); }
KIT_REL="$(sed -n '1s/^kit_rel  *//p' "$M" 2>/dev/null)"
[ -n "$KIT_REL" ] || KIT_REL="${K#"$REPO"/}"
if ! ok; then
  say "integrity check FAILED: restoring $KIT_REL from tag revive-stable"
  git -C "$REPO" checkout revive-stable -- "$KIT_REL/" >/dev/null 2>&1 || true
  ok || { say "tag restore insufficient: trying HEAD"; git -C "$REPO" checkout HEAD -- "$KIT_REL/" >/dev/null 2>&1 || true; }
  if ok; then say "kit restored OK"; else
    say "RESTORE FAILED: kit unusable"
    hook="${MATTERMOST_WEBHOOK_URL:-$(cat "$HOME/nim-watch/webhook" 2>/dev/null)}"
    [ -n "$hook" ] && curl -s -m 10 -X POST -H 'Content-Type: application/json' \
      -d "{\"text\":\"[sc-revive] $(date -u +%FT%TZ) CRITICAL: revival kit corrupted and restore FAILED ($REPO/$KIT_REL). Manual repair: run autonomy/revive/install.sh\"}" \
      "$hook" >/dev/null 2>&1
    exit 2
  fi
fi
[ -x "$K/sc-revive.sh" ] || chmod +x "$K/"*.sh 2>/dev/null
exec "$K/sc-revive.sh" "$@"