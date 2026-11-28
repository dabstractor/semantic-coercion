# autonomy/ — the kit that keeps the agent alive and pointed at the operator's goals

**Goal (operator, 2026-11-28):** rules + tools so an agent and its subagent swarm run independently on any
goal: design metrics that define success, iterate to improve them, invent new metrics, keep itself revived
**on the hour, every hour**. Prove it here, then package it as an agent skill.

## How revival works (no LLM in the trigger path)

```
sc-revive.timer (systemd, OnCalendar *:00:00, Persistent)  ─┐
crontab "0 * * * *" (independent daemon)                    ─┴─> ~/.config/sc-revive/boot.sh (integrity gate)
                                                                 └─> revive/sc-revive.sh <timer|cron>
   └─ STOP file?        → honor operator stop, exit 0
   └─ flock busy?       → this hour's run is already going; exit 0
   └─ self-heal         → re-enable the timer, restore the cron line (each path repairs the other)
   └─ (cron path runs via a transient systemd service: orphans are reaped by the cgroup, same as the timer)
   └─ models.conf chain → pi-bolt -p BRIEF.md  (auth.json-backed providers first), hard timeout 50 min
   └─ progress check    → repo HEAD or STATE.md changed?
   └─ ledger + heartbeat + Mattermost alert on: failed run, >66 min gap, 3 no-progress runs
```

The agent run itself follows `revive/BRIEF.md`: recover → pick one objective from `STATE.md` → do →
measure → liveness duty → externalize → `git commit`. `STATE.md` is its only durable memory; each run
starts with a fresh context window.

## Operator controls

| want | do |
|---|---|
| stop everything (beats all autonomy) | `touch ~/.pi/agent/STOP` |
| resume | `rm ~/.pi/agent/STOP` (next hour fires; or `autonomy/revive/sc-revive.sh manual`) |
| health | `autonomy/revive/status.sh` (exit 1 = unhealthy) |
| repair / reinstall | `autonomy/revive/install.sh` (idempotent; also re-captures provider keys) |
| watch | `journalctl --user -u sc-revive.service -f`, `~/.local/share/sc-revive/runs.jsonl`, `git log` |

Machine off or suspended = reprieve; `Persistent=true` fires one catch-up run when it returns.

## Failure matrix (each row: how it is detected, how it is survived)

| failure | survives because |
|---|---|
| timer disabled / masked / unit edited by a bad run | cron still fires; script re-enables the timer (selfheal) |
| a run corrupts, half-edits, or breaks the kit itself | `~/.config/sc-revive/boot.sh` (outside the repo) checks every kit file against a manifest of git tag `revive-stable` before each run and reverts; alerts if even that fails |
| cron daemon dead or line deleted | timer still fires; script restores the line |
| systemd user manager down | `Linger=yes` keeps it up; cron is independent |
| reboot / power loss | enabled timer + Persistent + cron line; linger |
| run hangs (provider stall, deadlock) | script `timeout` 50 min, then systemd TimeoutStartSec/RuntimeMaxSec 58 min, KillMode=control-group |
| run overlaps the next hour | flock + systemd oneshot: next trigger is a no-op |
| provider catalog breaks / env-key missing | models.conf chain: fast-fail (<90 s) → next candidate; auth.json-backed first |
| pi-bolt binary broken | logged as SELF-TEST/candidate failure; alert names the binary; install.sh re-renders |
| runs "succeed" but change nothing | progress check + noprogress streak alert at 3 |
| agent dies mid-run | STATE.md `working_on` + BRIEF step 2 recovery next hour |
| context exhaustion across days | fresh session every run; STATE.md is the memory |
| silent total failure (the 616-cycle kind) | ledger + fail streak + gap detection + **external** Mattermost alert |
| Mattermost webhook missing | logged as `ALERT (no webhook configured)` every run; status.sh shows last alert |
| secrets committed by `git add -A` | `.gitignore` covers `.env` and `__pycache__/` (verified by the run before commit) |

## Files
`STATE.md` ledger · `revive/BRIEF.md` per-run contract · `revive/sc-revive.sh` runner · `revive/sc-revive.{service,timer}`
units (`@@REPO@@` rendered by `revive/install.sh`) · `revive/models.conf` provider chain · `revive/status.sh` health.
Runtime state: `~/.local/share/sc-revive/` (runs.jsonl, heartbeat, logs, lock) · `~/.config/sc-revive/env` (0600 keys).
