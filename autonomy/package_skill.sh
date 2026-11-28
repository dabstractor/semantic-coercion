#!/usr/bin/env bash
# package_skill.sh — render autonomy/skill/ as a GENERATED artifact from sources (BACKLOG B17a).
#
# Sources of truth:
#   byte-identical copies : autonomy/revive/{sc-revive.sh,sc-revive.service,sc-revive.timer,
#                                            models.conf,boot.sh,status.sh}
#   templated copies      : revive/BRIEF.md, autonomy/GOVERNANCE.md, autonomy/STATE.md,
#                           autonomy/metrics.py   (@@REPO@@ / @@KIT_REL@@ / @@CFG@@ substituted)
#   generated             : SKILL.md (fixed frontmatter + repo-agnostic body)
#
# usage:
#   package_skill.sh            render skill/ (delete files no longer generated)
#   package_skill.sh --check     render to a temp dir; exit 1 listing any drift vs skill/
#
# @@ tokens are substituted from env (REPO, KIT_REL, CFG) or defaults. The current sources carry
# no @@ tokens, so substitution is a robust no-op by default; it exists so future sources and
# relocated installs can re-point the kit without editing the generator.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"     # = <repo>/autonomy
AUTONOMY="${AUTONOMY:-$SCRIPT_DIR}"
REVIVE="$AUTONOMY/revive"
REPO="${REPO:-$(cd "$AUTONOMY/.." && pwd -P)}"                   # @@REPO@@ default: repo root
KIT_REL="${KIT_REL:-autonomy/skill}"                             # @@KIT_REL@@ default
CFG="${CFG:-$HOME/.config/sc-revive}"                            # @@CFG@@ default
OUT="$REPO/$KIT_REL"

# Generated files, in a stable order.
BYTE_COPY=(sc-revive.sh sc-revive.service sc-revive.timer models.conf boot.sh status.sh install.sh)
# templated: "<generated name>=<source path>" (source resolved under $REPO)
TEMPLATED=(
  "BRIEF.md=$REVIVE/BRIEF.md"
  "GOVERNANCE.md=$AUTONOMY/GOVERNANCE.md"
  "STATE.md=$REVIVE/STATE.template.md"
  "metrics.py=$AUTONOMY/metrics.py"
)
EXPECTED=( "${BYTE_COPY[@]}" BRIEF.md GOVERNANCE.md STATE.md metrics.py SKILL.md )

# --------------------------------------------------------------------------- render helpers
copy_byte() { # $1=src $2=dst : byte-identical copy, mirroring source mode.
  cp "$1" "$2" && chmod --reference="$1" "$2"
}
render_template() { # $1=src $2=dst : substitute @@REPO@@/@@KIT_REL@@/@@CFG@@/@@TIMESTAMP@@.
  local e_repo e_rel e_cfg e_ts
  e_repo=$(printf '%s' "$REPO"    | sed -e 's/[&|\\]/\\&/g')
  e_rel=$(printf '%s' "$KIT_REL"  | sed -e 's/[&|\\]/\\&/g')
  e_cfg=$(printf '%s' "$CFG"      | sed -e 's/[&|\\]/\\&/g')
  e_ts=$(date -u +'%Y-%m-%dT%H:%MZ')
  if [[ "$2" == *.md ]]; then   # markdown keeps its hard line breaks
    sed -e "s|@@REPO@@|$e_repo|g" -e "s|@@KIT_REL@@|$e_rel|g" -e "s|@@CFG@@|$e_cfg|g" -e "s|@@TIMESTAMP@@|$e_ts|g" "$1" > "$2"
  else                            # code: strip trailing whitespace so `git diff --check` gates stay green
    sed -e "s|@@REPO@@|$e_repo|g" -e "s|@@KIT_REL@@|$e_rel|g" -e "s|@@CFG@@|$e_cfg|g" -e "s|@@TIMESTAMP@@|$e_ts|g" -e 's/[[:space:]]*$//' "$1" > "$2"
  fi
  chmod --reference="$1" "$2"
}
write_skill() { # $1=dst
  cat > "$1" <<'SKILL_EOF'
---
name: autonomy-kit
description: Recreate unattended hourly agent autonomy in any repository - an hourly systemd timer plus an independent cron trigger self-heal each other and revive an agent that keeps working the operator's goals without supervision, a ledger that survives context resets, metric-governed progress, a self-healing boot gate, and an operator STOP control. Use when installing, packaging, or repairing a self-reviving agent skill kit.
---

# autonomy-kit

The kit that keeps an agent alive and pointed at the operator's goals, hour after hour, unattended.
Install it in any repository to give an agent autonomous, ledger-driven continuity.

## What this kit provides

- **Hourly unattended revival** - a systemd timer and an independent cron entry fire each hour; each
  path self-heals the other, so a single failure does not stall revival.
- **Ledger-driven objectives** (`STATE.md`) - the agent's only durable memory across fresh context
  windows. Every run reads it first and rewrites it last.
- **Metric-governed progress** (`metrics.py`) - metrics are computed from real data (run logs, git
  history, heartbeat) and never fabricated; a run that changes nothing is a failure.
- **Self-healing boot gate** (`boot.sh`, `sc-revive.sh`) - before every run a boot gate re-verifies
  the kit against an integrity manifest drawn from a clean git tag and reverts any corruption.
- **Operator controls** - `~/.pi/agent/STOP` halts everything; `status.sh` gives a one-screen health
  check; runtime state lives under `~/.local/share/sc-revive/`, config under `~/.config/sc-revive/`.

## How revival runs

1. Timer (`sc-revive.timer`, hourly) or cron fires the boot gate (`boot.sh`).
2. The boot gate restores the kit from the clean tag if it is corrupted, then launches the runner
   (`sc-revive.sh`).
3. The runner builds the per-run contract from `BRIEF.md`, invokes the agent against the ledger, and
   appends one began/ended pair to the run log.

## The ledger - STATE.md

`STATE.md` is the single durable memory: goals, the metrics table, `working_on`, `next`, `lessons`,
`blockers`, and the run log. If a run-log line has no matching `ended`, that run died abnormally and
its `working_on` must be resumed before new work. Never edit older run-log lines.

## Metrics - metrics.py

Recompute every metric in the `STATE.md` table from real data each run; add one new candidate metric
when a better signal appears; when a value is unknown write `unmeasured` together with how it will be
measured. Run `python3 autonomy/metrics.py --format state` to update the table in place.

## The per-run contract - BRIEF.md

A run reads the operator doctrine and roadmap, then `STATE.md`, then the run log, recovers any
abnormal termination, picks exactly one bounded objective that fits the budget, does the work,
measures the outcome, updates the ledger, and commits. Stop launching new subagents at ~70% of the
budget. `~/.pi/agent/STOP` (if present) ends the run immediately and is never created or deleted by
the agent itself.

## Never-idle doctrine

The authoritative never-idle doctrine - loop until the budget is substantially used or the backlog
is genuinely empty, and never exit with unused budget unless `~/.pi/agent/STOP` exists - lives in
`~/.pi/agent/AGENTS.md`. Treat that file as the source of truth; this document only points to it and
does not restate or override it.

## Bundled files

All paths are relative to this skill directory.

- `SKILL.md` - this file (generated frontmatter + body)
- `BRIEF.md` - per-run contract
- `GOVERNANCE.md` - operating rules
- `STATE.md` - initial ledger
- `metrics.py` - metric computation
- `sc-revive.sh` - the runner
- `sc-revive.service` / `sc-revive.timer` - systemd units (installed under `~/.config/systemd/user`)
- `boot.sh` - the boot gate
- `status.sh` - health check (exit 1 = unhealthy)
- `models.conf` - provider chain

## Requirements

`pi-bolt` CLI on PATH, a systemd user session (with `loginctl enable-linger $USER`), a running `cron`
daemon, provider API keys in the shell environment, a `git` repository, and `python3`.

## Regenerating this skill

This skill is generated, not hand-edited. Edit the sources under `autonomy/revive/` and the canonical
`autonomy/` documents, then re-run `autonomy/package_skill.sh`. `autonomy/package_skill.sh --check`
fails if `skill/` has drifted from generation; `autonomy/tests/test_package_skill.sh` guards it.
SKILL_EOF
}

render_into() { # $1=target dir : produce the full generated skill tree there.
  local dst="$1" entry name src
  mkdir -p "$dst"
  for f in "${BYTE_COPY[@]}"; do
    [[ -f "$REVIVE/$f" ]] || { echo "ERROR: missing source $REVIVE/$f" >&2; return 1; }
    copy_byte "$REVIVE/$f" "$dst/$f"
  done
  for entry in "${TEMPLATED[@]}"; do
    name="${entry%%=*}"; src="${entry#*=}"
    [[ -f "$src" ]] || { echo "ERROR: missing source $src" >&2; return 1; }
    render_template "$src" "$dst/$name"
  done
  write_skill "$dst/SKILL.md"
}

orphans_in() { # $1=dir : list files present but not in EXPECTED (generated set).
  local dir="$1" p base found
  while IFS= read -r -d '' p; do
    base="${p##*/}"
    found=0
    for e in "${EXPECTED[@]}"; do [[ "$e" == "$base" ]] && { found=1; break; }; done
    [[ "$found" == 1 ]] || printf '%s\n' "$base"
  done < <(find "$dir" -type f -print0)
}

# --------------------------------------------------------------------------- modes
mode_render() {
  [[ -d "$REVIVE" ]] || { echo "ERROR: revive source dir not found: $REVIVE" >&2; exit 2; }
  render_into "$OUT" || exit 2
  # Delete files no longer generated (superseded fork leftovers).
  local orphan
  while IFS= read -r orphan; do
    [[ -n "$orphan" ]] || continue
    rm -f "$OUT/$orphan" && echo "removed (no longer generated): $KIT_REL/$orphan"
  done < <(orphans_in "$OUT")
  echo "rendered $KIT_REL/ -> ${#EXPECTED[@]} files"
}

mode_check() {
  [[ -d "$REVIVE" ]] || { echo "ERROR: revive source dir not found: $REVIVE" >&2; exit 2; }
  local tmp rc=0 f entry name src orphan msg=""
  tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' RETURN
  render_into "$tmp" || return 2
  # content drift or missing files in the live skill/
  for f in "${EXPECTED[@]}"; do
    if [[ ! -f "$OUT/$f" ]]; then msg+="MISSING: $KIT_REL/$f\n"
    elif ! cmp -s "$tmp/$f" "$OUT/$f"; then msg+="DRIFT:   $KIT_REL/$f\n"; fi
  done
  # files in the live skill/ that are not generated
  while IFS= read -r orphan; do
    [[ -n "$orphan" ]] || continue
    msg+="ORPHAN:  $KIT_REL/$orphan (not generated; remove it)\n"
  done < <(orphans_in "$OUT")
  if [[ -n "$msg" ]]; then
    printf "$msg" >&2
    echo "FAIL: $KIT_REL/ differs from generation. Re-run package_skill.sh (no --check)." >&2
    return 1
  fi
  echo "OK: $KIT_REL/ matches generation (${#EXPECTED[@]} files)"
}

case "${1:-}" in
  --check) mode_check ;;
  ""       ) mode_render ;;
  *) echo "usage: $0 [--check]" >&2; exit 2 ;;
esac