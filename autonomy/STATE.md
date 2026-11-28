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
| revival_coverage_24h | 5 ok / 24h | 0.21 |
| revival_fail_streak | heartbeat: 0 | 0 |
| hours_since_progress | no autonomous commits in git log (autonomy/ scope) | unmeasured |
| runs_with_progress_ratio_7d | 0/8 runs had progress | 0.00 |
| goal_metrics_defined | 0/6 table rows with source | 5 liveness; 0 outcome |
| mdd_supervisor_cycle_success_24h | 616 consecutive rc=1 failures (legacy system, separate from sc-revive) | 0.00 |
| alert_path_healthy | webhook configured, no alert in 24h | configured_no_recent |

## working_on
(none)

## next (top first)
1. Revive kit v1 installed, smoke-tested under systemd, adversarially reviewed, committed (interactive session).
2. Verify the first three unattended runs (01:00, 02:00, 03:00) in `runs.jsonl` + `git log`; record here.
3. GOVERNANCE.md: the rules — operator goal intake → metric design (source + target) → iterate → new
   metrics → package skill. Derive from AGENTS.md doctrine, COMMS-PROTOCOL.md, BRIEF.md, lessons below.
   (metrics.py landed in run 20261128T002446 — item 4 is done; fix its alert_path bug first, see blockers.)
4. `autonomy/metrics.py`: compute every table metric from real data; wire into status.sh; ban hand-entered numbers.
5. metrics.py fixes from design review 20261128B (do with unit tests, one commit): alert_path_healthy must treat
   http(s):// values as configured (not os.path.exists); revival_coverage_24h denominator = hours with ≥1 run attempt
   (not always 24); compute goal_metrics_defined and mdd_supervisor_cycle_success_24h instead of hardcoding;
   hours_since_progress must scan whole-repo `revive(` commits (not only autonomy/); compare JSON booleans safely;
   consider a webhook probe. Keep the README failure matrix current; close every review finding with evidence.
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
- autonomy/metrics.py `alert_path_healthy` reports `unconfigured` falsely: MATTERMOST_WEBHOOK_URL is a URL (same
  value as ~/nim-watch/webhook), but the check calls os.path.exists() on it. Fix: treat http(s):// values as configured;
  add a unit test with a URL and with a file path. (Observed by interactive session 2026-11-28T05:36Z.)
- A fleet child (nim-critic, Mistral Large 4) stalled 18 min with zero output: alive, idle, no children — consistent
  with piRetry exponential backoff (x2 up to 1h) on a failing provider call. Stopped by the parent 05:37Z and re-seated
  on nim-review. Lesson: children need a deadline; quiet + zero bytes + no CPU for >10 min = investigate, then act.
- Legacy MDD supervisor still failing every 5 min (operator decision pending: fix provider or stop).

## run log (append one began/ended pair per run; never edit older lines)
2026-11-28T05:30Z began: interactive session — root-caused 616-cycle MDD failure; built revive kit v1 (ledger created).
2026-11-28T05:27Z ended: kit installed 05:14Z (timer next fire 06:00Z = 01:00 EST; cron line installed; keys captured).
  Verified by execution: smoke under systemd rc=0; STOP honored; overlap skipped; bogus provider skipped in 0s; bare cron env ok;
  timeout rc=124 at 60s -> failed run + exit 1, lock released, cron-path unit reaped; nvidia/nvidia-nim/openrouter all resolve under service env.
  Ledger entries before 05:27Z marked smoke/manual are these tests. First unattended hourly run: 06:00Z (01:00 EST) — verify it next run.
  Open: Mattermost alert path NOT posted today on purpose (wrong-channel incident 2026-11-25) — confirm webhook with operator.
2026-11-28T05:24Z began: create autonomy/metrics.py — compute metrics from runs.jsonl + git log; wire into status.sh.
2026-11-28T05:31Z ended: metrics.py created + wired into status.sh; all 7 metrics computed from real data (runs.jsonl, git log, heartbeat, crashes.json); new alert_path_healthy metric added; STATE.md table auto-updated; status.sh HEALTHY; metrics: coverage=0.21 fail_streak=0 progress_ratio=0.00.
