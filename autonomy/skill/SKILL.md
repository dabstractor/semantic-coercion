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
