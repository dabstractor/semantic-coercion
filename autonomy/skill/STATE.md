# STATE — autonomy kit ledger (the single durable memory of the hourly agent)

Every sc-revive run reads this first and rewrites it last. If a run-log line has
no matching `ended`, that run died abnormally: resume its `working_on`.

Operator goals (2026-11-28): P1 = rules + tools for an agent and its swarm to run
independently on any goal — design success metrics, iterate on them, invent new
ones; keep itself alive; then package as an agent skill. P2 = semantic-coercion
research (secondary). See revive/BRIEF.md for the per-run contract.

## Metrics (recomputed from runs.jsonl + git log every run; never fabricated)

| metric | definition / source | 2026-11-28T16:16Z |
|---|---|---|
| revival_coverage_24h | hours with ≥1 ok run / hours with ≥1 attempt (24h) | unmeasured |
| revival_fail_streak | consecutive failed runs from heartbeat | unmeasured |
| gap_max_24h | max minutes between consecutive ok runs (24h) | unmeasured |
| budget_utilization | elapsed_s/3000 per timer run (latest + mean) | unmeasured |
| hours_since_progress | hours since last autonomous revive( commit | unmeasured |
| runs_with_progress_ratio_7d | runs with progress / total runs (7d) | unmeasured |
| goal_metrics_defined | table rows with source+target / total rows | unmeasured |
| mdd_supervisor_cycle_success_24h | ok cycles / total cycles in last 24h | unmeasured |
| alert_path_healthy | webhook configured and delivering | unmeasured |
| consecutive_healthy_runs | consecutive unattended HEALTHY runs (G44 gate) | unmeasured |

## working_on
[initialized by first run — replace this section]

## next (top first)
1. Revive kit v1 installed, smoke-tested under systemd, adversarially reviewed, committed (interactive session).
2. Verify the first three unattended runs in `runs.jsonl` + `git log`; record here.
3. GOVERNANCE.md: the rules — operator goal intake → metric design (source + target) → iterate → new metrics → package skill.
4. `autonomy/metrics.py`: unit tests for the design-review fixes.
5. Operator decision pending: legacy mdd supervisor — stop it or fix its provider.
6. Skill packaging: SKILL.md + install.sh that works from a fresh directory (relocation test).
7. Gate check: 7 consecutive HEALTHY unattended runs + 3 runs with measurable progress → package as installable pi package (GOVERNANCE.md G44).
8. Package autonomy kit as installable pi package: nim-swarm skill.
9. B6 governance-review — operator approval per G46, then merge proposed patch.
10. Implement B2b metrics-framework: remaining collectors for P3, O1-O10, R-* metrics.
11. Implement B5 mdd-audit in lane/mdd-audit: MDD-LEGACY-AUDIT.md with keep/port/drop decisions.

## lessons (evidence-backed)
- Provider keys sourced from shell env do not exist under systemd/cron → capture via EnvironmentFile.
- A loop that fails fast and alerts only into its own DB is indistinguishable from sleep → external alert + visible ledger.
- "Verified" means executed under the real trigger environment (systemd-run), not from an interactive shell.
- Keep the LLM out of the trigger path: revival = dumb bash + systemd timer + cron.
- Unit tests for metrics.py design-review fixes validate the fixes independently of the runtime environment.
- Relocation-safe skill installer works with isolated state dir.

## blockers
- nim-* subagents pin `nvidia-nim/*` models; under systemd they resolve only if NVIDIA_NIM_API_KEY is captured.
- Legacy MDD supervisor still failing every 5 min (operator decision pending: fix provider or stop).

## run log (append one began/ended pair per run; never edit older lines)
[initialized by first run — replace this section]