# STATE — autonomy kit ledger (the single durable memory of the hourly agent)

Every sc-revive run reads this first and rewrites it last. If a run-log line has
no matching `ended`, that run died abnormally: resume its `working_on`.

Operator goals (2026-11-28): P1 = rules + tools for an agent and its swarm to run
independently on any goal — design success metrics, iterate on them, invent new
ones; keep itself alive; then package as an agent skill. P2 = semantic-coercion
research (secondary). See revive/BRIEF.md for the per-run contract.

## Metrics (recomputed from runs.jsonl + git log every run; never fabricated)

| metric | definition / source | 2026-11-28T05:30Z |
|---|---|---|
| revival_coverage_24h | ok runs / hours in last 24h — `runs.jsonl` | 0.00 (no hourly mechanism existed until now) |
| revival_fail_streak | consecutive failed runs — heartbeat | 0 (reset after deliberate failure-injection tests, all of which behaved as designed) |
| hours_since_progress | hours since last autonomous commit — `git log` | ~71 (last autonomous commit 2026-11-25 02:09 -0500) |
| runs_with_progress_ratio_7d | runs with progress / runs — `runs.jsonl` | unmeasured (no runs yet) |
| goal_metrics_defined | metrics with data source + target | 5 liveness; 0 outcome metrics yet |
| mdd_supervisor_cycle_success_24h | rc=0 cycles / cycles, separate legacy system | 0.00 (616 consecutive rc=1 failures) |

## working_on
(none — ledger created by the interactive session on 2026-11-28)

## next (top first)
1. Revive kit v1 installed, smoke-tested under systemd, adversarially reviewed, committed (interactive session).
2. Verify the first three unattended runs (01:00, 02:00, 03:00) in `runs.jsonl` + `git log`; record here.
3. GOVERNANCE.md: the rules — operator goal intake → metric design (source + target) → iterate → new
   metrics → package skill. Derive from AGENTS.md doctrine, COMMS-PROTOCOL.md, BRIEF.md, lessons below.
4. `autonomy/metrics.py`: compute every table metric from real data; wire into status.sh; ban hand-entered numbers.
5. Keep the README failure matrix current; close every review finding with evidence.
6. Operator decision pending: legacy mdd supervisor (alive, failing every 5 min) — stop it or fix its provider.
7. Skill packaging: SKILL.md + install.sh that works from a fresh directory (relocation test).

## lessons (evidence-backed)
- Provider keys sourced from shell env (NVIDIA_NIM_API_KEY, OPENROUTER_API_KEY) do not exist under
  systemd or cron → those providers vanish → "No models match pattern" → rc=1 in 2 s. Fix: EnvironmentFile
  + try auth.json-backed providers first. Evidence: mdd cycle logs 2026-11-27/28.
- A loop that fails fast and alerts only into its own DB is indistinguishable from sleep (616 cycles
  ≈ 2 days). Fix: external alert (Mattermost), fail-streak counters, gap detection, visible ledger.
- "Verified" means executed under the real trigger environment (systemd-run), not from an interactive shell.
- Keep the LLM out of the trigger path: revival = dumb bash + systemd timer + cron; the agent only does work.

## blockers
- nim-* subagents pin `nvidia-nim/*` models; under systemd they resolve only if NVIDIA_NIM_API_KEY is in
  ~/.config/sc-revive/env (install.sh step 4 captures it when run from an interactive shell).

## run log (append one began/ended pair per run; never edit older lines)
2026-11-28T05:30Z began: interactive session — root-caused 616-cycle MDD failure; built revive kit v1 (ledger created).
2026-11-28T05:27Z ended: kit installed 05:14Z (timer next fire 06:00Z = 01:00 EST; cron line installed; keys captured).
  Verified by execution: smoke under systemd rc=0; STOP honored; overlap skipped; bogus provider skipped in 0s; bare cron env ok;
  timeout rc=124 at 60s -> failed run + exit 1, lock released, cron-path unit reaped; nvidia/nvidia-nim/openrouter all resolve under service env.
  Ledger entries before 05:27Z marked smoke/manual are these tests. First unattended hourly run: 06:00Z (01:00 EST) — verify it next run.
  Open: Mattermost alert path NOT posted today on purpose (wrong-channel incident 2026-11-25) — confirm webhook with operator.
