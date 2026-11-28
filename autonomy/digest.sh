#!/usr/bin/env bash
# digest.sh — one daily summary: metrics trend, commits, blockers, backlog health.
#   digest.sh          print
#   digest.sh --post   post to Mattermost ($MATTERMOST_WEBHOOK_URL or ~/nim-watch/webhook), at most once per 23h
#   digest.sh --post --force   ignore the 23h guard
# Called by the hourly agent (BRIEF step 12) so digest liveness == revival liveness; no extra timer.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; REPO="$(cd "$HERE/.." && pwd)"
STATE_DIR="${SC_REVIVE_STATE:-$HOME/.local/share/sc-revive}"; STAMP="$STATE_DIR/last_digest"; OUT="$STATE_DIR/digest.md"
MODE="${1:-}"; FORCE="${2:-}"
if [ "$MODE" = "--post" ] && [ "$FORCE" != "--force" ] && [ -f "$STAMP" ] && [ $(( $(date +%s) - $(cat "$STAMP" 2>/dev/null || echo 0) )) -lt 82800 ]; then
  echo "digest already posted <23h ago"; exit 0; fi
{
  echo "*sc-revive daily digest — $(date '+%a %Y-%m-%d %H:%M %Z')*"
  echo "timer: *$(systemctl --user is-active sc-revive.timer 2>/dev/null)* · next $(systemctl --user show sc-revive.timer -p NextElapseUSecRealtime --value 2>/dev/null) · status: $("$HERE/revive/status.sh" >/dev/null 2>&1 && echo HEALTHY || echo UNHEALTHY)"
  echo "*Metrics*"
  python3 "$HERE/metrics.py" --all --format md 2>/dev/null || python3 "$HERE/metrics.py" --format json 2>/dev/null | head -30
  echo "*Commits (24h):* $(git -C "$REPO" log --since='24 hours ago' --oneline | wc -l)"
  git -C "$REPO" log --since='24 hours ago' --format='· %s' | cut -c1-90 | head -6
  echo "*Blockers (STATE.md):* $(awk '/^## blockers/{f=1;next} /^## /{f=0} f && /^- /' "$REPO/autonomy/STATE.md" | wc -l) open"
  echo "*Backlog:* $(grep -c '^- \[ \]' "$REPO/autonomy/BACKLOG.md" 2>/dev/null) open · $(grep -c '^- \[x\]' "$REPO/autonomy/BACKLOG.md" 2>/dev/null) done · lanes: $(git -C "$REPO" worktree list | wc -l)"
} > "$OUT" 2>/dev/null
if [ "$MODE" = "--post" ]; then
  hook="${MATTERMOST_WEBHOOK_URL:-$(cat "$HOME/nim-watch/webhook" 2>/dev/null)}"
  [ -n "$hook" ] || { echo "no webhook configured"; cat "$OUT"; exit 1; }
  python3 - "$hook" "$OUT" <<'PY'
import json, sys, urllib.request
body = json.dumps({"text": open(sys.argv[2]).read()}).encode()
urllib.request.urlopen(urllib.request.Request(sys.argv[1], data=body, headers={"Content-Type": "application/json"}), timeout=10)
PY
  echo "$(date +%s)" > "$STAMP"; echo "digest posted"
else cat "$OUT"; fi
