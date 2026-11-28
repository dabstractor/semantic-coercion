#!/usr/bin/env bash
# context_guard.sh — context budget for a session. Exit 0 = ok, 1 = WARN (≥75% of limit), 2 = HARD (≥ limit).
# Usage: context_guard.sh [session.jsonl]   (default: newest top-level session file for this cwd)
# Limit: CONTEXT_LIMIT env (default 400000). Doctrine (~/.pi/agent/AGENTS.md): at WARN write the handoff and
# finish only mechanical steps; at HARD write the handoff and END the session/run immediately.
set -uo pipefail
LIMIT="${CONTEXT_LIMIT:-400000}"; WARN=$(( LIMIT * 75 / 100 ))
DIR="${PI_CODING_AGENT_SESSION_DIR:-$HOME/.pi/agent/sessions}/--$(pwd | sed 's|/|-|g')--"
F="${1:-${PI_SESSION_FILE:-$(ls -t "$DIR"/*.jsonl 2>/dev/null | head -1)}}"
[ -r "$F" ] || { echo "context_guard: no session file found for $PWD (pass a path)"; exit 0; }
python3 - "$F" "$LIMIT" "$WARN" <<'PY'
import json, sys
f, limit, warn = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); last = None
for l in open(f):
    try: r = json.loads(l)
    except Exception: continue
    m = r.get("message") if isinstance(r.get("message"), dict) else {}
    if m.get("role") == "assistant" and m.get("usage"): last = m["usage"]
if not last: print("context_guard: no usage recorded yet"); sys.exit(0)
ctx = int(last.get("totalTokens") or (int(last.get("input", 0)) + int(last.get("cacheRead", 0)) + int(last.get("output", 0))))
pct = ctx * 100 // limit
state = "HARD" if ctx >= limit else "WARN" if ctx >= warn else "ok"
print(f"context: {ctx:,} tokens = {pct}% of {limit:,} -> {state} (warn >= {warn:,}; hard >= {limit:,})")
sys.exit(2 if ctx >= limit else 1 if ctx >= warn else 0)
PY
