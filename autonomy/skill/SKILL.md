---
name: autonomy-kit
description: "Autonomous agent revival kit — rules + tools so an agent and its subagent swarm run independently on any operator goal. Hourly revival via systemd timer + cron, ledger-driven objectives, metric-governed progress, self-healing boot gate, external alerting. Package this skill to reproduce the autonomy infrastructure in any repo."
allowed-tools: Bash(autonomy/revive/*), Bash(git:*), Bash(systemctl:*), Bash(crontab:*), Bash(python3:*), Bash(pi-bolt:*)
---

> **STATUS (2026-11-28): SUPERSEDED — do not install this copy.** It is a hand-maintained fork of
> `autonomy/revive/` that drifted within 3 hours (dropped the never-idle doctrine; relocation test
> wrote into the live ledger). Tracked by BACKLOG B17: the skill will be GENERATED from revive/ and
> identity-checked. Source of truth: autonomy/revive/ + AGENTS.md doctrine.

# autonomy-kit

**The kit that keeps an agent alive and pointed at the operator's goals — hour after hour, unattended.**

This skill packages the complete autonomous revival infrastructure proven in `semantic-coercion/autonomy/`. Install it in any repository to give an agent:
- **Hourly unattended runs** via systemd timer + independent cron (each path self-heals the other)
- **Ledger-driven objectives** (`STATE.md`) — the agent's only durable memory across fresh context windows
- **Metric-governed progress** (`metrics.py`) — 7 computed metrics from real data, never fabricated
- **Self-healing boot gate** — integrity manifest from git tag `revive-stable` reverts corrupted kit files before every run
- **External alerting** — Mattermost webhook on failures, gaps, and no-progress streaks
- **Operator controls** — `~/.pi/agent/STOP` halts everything; `status.sh` is one-screen health

---

## Quick install (from a fresh directory)

```bash
# 1. Clone or copy the skill to your repo (or any target dir)
git clone https://github.com/your-org/autonomy-kit.git autonomy/skill
# OR: copy from source repo
cp -r /path/to/semantic-coercion/autonomy/skill ./autonomy/skill

# 2. Run the install script from your repo root
cd /your/repo/root
./autonomy/skill/install.sh

# 3. Verify health
./autonomy/skill/status.sh
# → Should print "HEALTHY" with timer active, cron line present, all metrics computed
```

The install script is **relocation-safe**: it detects the repo root from its own location, renders systemd units with the correct path, captures provider keys from your current shell into `~/.config/sc-revive/env`, and runs a smoke test under the real systemd environment.

---

## What gets installed

| Component | Location | Purpose |
|---|---|---|
| `sc-revive.sh` | `~/.config/sc-revive/boot.sh` (copy) | Boot gate + runner; runs from cron & timer |
| `sc-revive.service` | `~/.config/systemd/user/` | Systemd oneshot service (timer target) |
| `sc-revive.timer` | `~/.config/systemd/user/` | Hourly timer (`OnCalendar=*:00:00`, `Persistent=true`) |
| `models.conf` | `~/.config/sc-revive/` | Provider chain (auth.json-backed first) |
| `BRIEF.md` | `~/.config/sc-revive/` | Per-run contract (copied from kit) |
| `status.sh` | `~/.config/sc-revive/` | Health check (exit 1 = unhealthy) |
| `metrics.py` | `autonomy/metrics.py` | Computes 7 metrics from runs.jsonl, git log, heartbeat, crashes.json |
| `STATE.md` | `autonomy/STATE.md` | Ledger: goals, metrics table, working_on, next, lessons, blockers, run log |
| `GOVERNANCE.md` | `autonomy/GOVERNANCE.md` | 47 rules derived from AGENTS.md, COMMS-PROTOCOL.md, BRIEF.md, lessons |
| Cron line | `crontab -l` | Independent hourly trigger (`flock`-deduped with timer) |

Runtime state lives in `~/.local/share/sc-revive/` (runs.jsonl, heartbeat, logs, lock) — **outside the repo** so it survives repo operations.

---

## Operator controls

| Action | Command |
|---|---|
| Stop all revival (beats autonomy) | `touch ~/.pi/agent/STOP` |
| Resume | `rm ~/.pi/agent/STOP` |
| Health check | `autonomy/skill/status.sh` (or `~/.config/sc-revive/status.sh`) |
| Repair / re-capture keys | `autonomy/skill/install.sh` (idempotent) |
| Manual run | `autonomy/skill/sc-revive.sh manual` |
| Watch logs | `journalctl --user -u sc-revive.service -f` |
| View ledger | `tail -f ~/.local/share/sc-revive/runs.jsonl` |

---

## How a run works (BRIEF.md contract)

1. **READ** — AGENTS.md, ROADMAP.md, COMMS-PROTOCOL.md, STATE.md, runs.jsonl, crashes.json
2. **RECOVER** — If last run has no `ended`, resume its `working_on`
3. **PICK** — One bounded objective from `STATE.md next` (top unfinished)
4. **DO** — Delegate to `nim-*` subagents per COMMS-PROTOCOL.md; provider failure = do directly, record in `blockers`
5. **MEASURE** — Recompute all metrics from real data; add one new candidate metric if better signal exists
6. **LIVENESS DUTY** — Run `status.sh`; if unhealthy, run `install.sh`, confirm clean
7. **EXTERNALIZE** — Update STATE.md (working_on, next, lessons, blockers, metrics, run log)
8. **COMMIT** — `git add -A && git commit -m "revive(<timestamp>): <outcome>"`

---

## Metrics (computed by `metrics.py` every run)

| Metric | Source | Healthy target |
|---|---|---|
| `revival_coverage_24h` | runs.jsonl — hours with ok / hours with attempts | ≥ 0.9 |
| `revival_fail_streak` | heartbeat — consecutive failed runs | 0 |
| `hours_since_progress` | git log — autonomous `revive(` commits | ~0 (fresh commit each run) |
| `runs_with_progress_ratio_7d` | runs.jsonl — runs with `progress=true` / total | > 0.3 |
| `goal_metrics_defined` | STATE.md table — rows with source+target | 7/7 |
| `mdd_supervisor_cycle_success_24h` | MDD supervisor logs (legacy) | ≥ 0.9 or retired |
| `alert_path_healthy` | webhook configured + alert in last 24h | `healthy` or `configured_no_recent` |

Run `python3 autonomy/metrics.py --format state` to update the STATE.md table in place.

---

## Subagent delegation (COMMS-PROTOCOL.md)

The kit includes a subagent roster (in `models.conf` chain) for specialized work:

| Agent | Model | Role |
|---|---|---|
| `nim-coder` | Mistral Large 4 | Primary implementer — writes/edits/runs until green |
| `nim-critic` | Mistral Large 4 | Council critic — adversarial cross-examiner |
| `nim-general` | MiniMax M3.1 Flash | Generalist overflow |
| `nim-mini` | Nemotron 3.5 Bolt E4B | Tiny quick-lookup (64K ctx) |
| `nim-omni` | Nemotron 3 Nano Omni 30B | Cheap generalist with vision |
| `nim-patcher` | Laguna XS 2.1 | Fast surgical editor |
| `nim-planner` | Step 5 Preview | Planning — dependency-ordered task trees |
| `nim-research` | Kimi K3.1 Pro | Long-context analyst (1M ctx) |
| `nim-review` | Nemotron 3 Ultra 550B | Adversarial read-only reviewer |
| `nim-scout` | Nemotron 3.5 Lightning | Fast recon & triage |
| `nim-validator` | Nemotron 3.5 Lightning | Verification runner — executes tests/builds/lints |
| `nim-vision` | Nemotron 3.5 Super VL 120B | Vision analyst — screenshots, diagrams, UI diffs |

Launch with `subagent` tool, briefs carry `briefId`, children echo it in supervisor asks, native completion wakes parent — **no polling**.

---

## Requirements

- `pi-bolt` CLI installed and in PATH
- `systemd` user session with `loginctl enable-linger $USER`
- `cron` daemon running (second independent trigger)
- Provider API keys in shell env (`NVIDIA_NIM_API_KEY`, `OPENROUTER_API_KEY`) — captured by `install.sh` into `~/.config/sc-revive/env` (0600)
- `git` repo (for `revive-stable` tag and commit history)
- `python3` (for `metrics.py`)

---

## Relocation test (proves skill works from any directory)

```bash
mkdir /tmp/autonomy-test && cd /tmp/autonomy-test
git init
# Copy skill here (simulating fresh clone)
cp -r /path/to/autonomy/skill .
./skill/install.sh
./skill/status.sh  # → HEALTHY
```

The install script uses `$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)` to find the repo root, so it works regardless of where you invoke it from.

---

## Files in this skill

```
autonomy/skill/
├── SKILL.md              # This file
├── install.sh            # Relocation-safe installer
├── sc-revive.sh          # Runner (copied to ~/.config/sc-revive/boot.sh)
├── sc-revive.service     # Systemd service unit
├── sc-revive.timer       # Systemd timer unit
├── models.conf           # Provider chain
├── BRIEF.md              # Per-run contract
├── status.sh             # Health check
├── metrics.py            # Metrics computation
├── STATE.md.template     # Initial ledger (copied to autonomy/STATE.md)
└── GOVERNANCE.md.template # Rules (copied to autonomy/GOVERNANCE.md)
```

---

## Updating the skill

After improving the kit in the source repo (`semantic-coercion/autonomy/`):

1. Commit the changes in the source repo
2. Run `autonomy/revive/install.sh` there (moves `revive-stable` tag, refreshes manifest)
3. Copy the updated skill files to the skill package
4. Bump the skill version in `SKILL.md` frontmatter if schema changes

---

## License

MIT — use freely in any project.