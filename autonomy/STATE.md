# STATE — autonomy kit ledger (the single durable memory of the hourly agent)

Every sc-revive run reads this first and rewrites it last. If a run-log line has
no matching `ended`, that run died abnormally: resume its `working_on`.

Operator goals (2026-11-28): P1 = rules + tools for an agent and its swarm to run
independently on any goal — design success metrics, iterate on them, invent new
ones; keep itself alive; then package as an agent skill. P2 = semantic-coercion
research (secondary). See revive/BRIEF.md for the per-run contract.

## Metrics (recomputed from runs.jsonl + git log every run; never fabricated)

| metric | definition / source | 2026-11-29T00:41Z |
|---|---|---|
| revival_coverage_24h | 12h ok / 18h with attempts | 0.67 |
| revival_fail_streak | heartbeat: 0 | 0 |
| gap_max_24h | max gap: 434.9 min between 31 intervals | 434.92 |
| budget_utilization | latest: 0.149, mean: 0.493 across 18 runs | {'latest': 0.149, 'mean': 0.493} |
| hours_since_progress | last: revive(20261128T190000): validate STOP gate and persist orchestrator ownership at 2026-11-29T00:40:34+00:00 | ~0 |
| runs_with_progress_ratio_7d | 17/43 runs had progress | 0.40 |
| goal_metrics_defined | parsed from STATE.md table (11 rows) | 1/11 table rows with source+target |
| mdd_supervisor_cycle_success_24h | 0/142 cycles ok in 24h (fail streak: 142) | 0.00 |
| alert_path_healthy | webhook file configured, last alert 112 min ago | healthy |
| consecutive_healthy_runs | runs.jsonl — target: >=7 consecutive HEALTHY (G44 gate), current: 1 | 1 |
| auth_expiry_days | min days to expiry: 9.1 across 1 providers | 9.1 |

## working_on — 20261129T115948Z B48/B49 tooling selection (operator-directed)
- B48/B49 INITIAL SELECTION COMPLETE: `lane/tooling-bakeoff` commit 5fed058 gate PASS. Better-harness advances to isolated canary (1,563 pass/0 fail/7 skip), Hamdi is lightweight fallback (62 pass/0 fail), tintinweb/interactive remain source-reviewed, and incumbent nicobailon 0.90.0 stays production pending matched runtime. Communication = native supervisor/canary callbacks + scoped remote-pi unicast + MCP tools + Mattermost; A2A deferred. Runtime performance is explicitly INCONCLUSIVE.
- CREDIT FAILURE MEASURED: three nim-research timeouts produced zero artifacts; one scout produced one report. Total 43 requests / 912,398 reported total tokens; no further model-backed tooling round launched. Direct WAN source inspection and deterministic unit tests followed. This rejects the routing/budget design, not a fabricated package performance claim. B51 now blocks future model rounds until an aggregate research+runtime circuit breaker passes fixtures.
- B50 IMPLEMENTED: `lane/evidence-tooling` commit d1c675d adds SQLite schema/migration, idempotent JSON importers, validity-aware search, tool manifests, docs, and 7 tests. Real import/query PASS: 15 candidates, 46 runs, 27 valid-cost/19 truncated, 82,368 total and 41,247 valid-cost tokens, 0 score rows, 7 tools. Focused 7/7 PASS; full 68 PASS/1 FAIL is the legacy MDD test reproduced on main. Awaiting baseline repair + interactive merge.
- METRICS: I6=912,398 reported tokens per one usable research artifact (with 3 zero-artifact timeouts); O13=1.0. B48/B49 move R-task/O10/I4/I5 and O13/I2; B50 moves O2/O7/O10. WAN/inbound external replies allowed; no unsolicited external work or additional subagent launches after the cap breach.

### Previous handoff — 20261129T013100Z B45 strategic timeline (interactive operator request)
- COMPLETE IN LANE: `docs/STRATEGIC-TIMELINE.md` plus `autonomy/docs/MORNING-IMPROVEMENT-RITUAL.md`, `lane/strategic-timeline` HEAD 51748dd. The plan defines P0–P5 priorities, capacity shifts, dated gates through 2026-12-31, and recurring self-improvement. B47 adds the daily 09:00-local task list, 30-minute target/3-hour cap, I1–I5 metrics, and B48's four-package isolated bake-off.
- VALIDATED: independent nim-review run 1bdf2345-633e-4f58-8bbb-a1aeefc82788 returned 10 findings; corrections distinguish autonomy-skill packaging from gated Phase-3 nim-swarm work, require interactive merge and collectors before dependent gates, add B46, separate PRD-B from SC-4, freeze held-back artifacts technically, and define slip/reset rules. Morning document required-marker check passed 19/19; final combined lane gate PASS at 51748dd.
- SCOPE VIOLATION + CORRECTION: the earlier 14 deliveries went to unrelated repositories and were operator-corrected. They do not count as valid distribution. No further external messages—including corrective follow-ups—were sent. AGENTS/COMMS now require recipient cwd inside this repository and prohibit generic broadcast. Repository agents inherit the docs through scoped global AGENTS/ROADMAP references and native briefs; no same-repo mesh peer was online at the last inventory.
- METRICS: O13 remains manually 1/1=1.0. Executed O9 after the scope correction: 18.059/day (2 explicit corrections / 0.111 observed days; short window). I1–I5 are defined but unmeasured until the first ritual; B46 owns O12 automation. L3/L4 labels corrected to automated from executed main collectors. No autonomy/revive/* source edited; status.sh HEALTHY.

### Previous handoff — 20261128T190000 B26 boot STOP regression
- STARTUP/RECOVERY: 20261128T180000 has a matching ended line and runs.jsonl records rc=0; no newer crashes.json entries; STOP absent; status.sh HEALTHY with timer/cron active.
- B26 TEST COMPLETE: `lane/boot-stop-regression` commit fd23950 adds only `autonomy/tests/test_boot_stop.sh`; parent executed all 6 assertions PASS (STOP with no args, STOP with broken kit blocks runner+repair, no-STOP control reaches runner). Full gate executed: B26 test, syntax, lane tests, and diff checks PASS; inherited package drift (`models.conf`, generated `metrics.py` placeholder) FAILS and remains owned by B40. Awaiting baseline fix + interactive merge.
- B25 DOCUMENTATION COMPLETE: `lane/session-start-liveness-doc` commit 8536616 changes only `autonomy/README.md`; parent executed its documentation gate PASS. It records the root-timer recovery design and non-root agent security boundary, explicitly untested; the verified user timer+cron default remains unchanged. Awaiting interactive merge.
- OPERATOR RULE LANDED: `~/.pi/agent/AGENTS.md` and `~/.pi/agent/COMMS-PROTOCOL.md` now require an active orchestrator below 300K context to retain ownership during a conflict, notify the peer with session/run identity, ask it to relinquish control, and preserve its work. A 50–80K token session is not a handoff reason; 300K WARN/400K HARD remain authoritative.
- CONFLICT RESOLVED: the peer returned two correlated terminal replies relinquishing main, ledger, and orchestration to this run, with `activeChildren=[]` and `activeLaunches=[]`. Its B24 handoff names `lane/run-telemetry` commit 117053f and no live child; B25 ownership transferred here. These delayed replies—not the earlier delivery ACKs—are the terminal evidence.
- METRICS: O13=1.0 (1/1 detected conflict had explicit ownership notice + terminal peer handoff + preserved lanes; duplicate replies deduplicated). The operator's new ownership rule was logged as one explicit correction. Executed B42 collector: O9=24.264 corrections/day (1 event / 0.041 observed days; honestly a very short window). B25 moves measured L1=0.67 and L3=434.92 min; documentation alone does not claim to improve those values. All 11 main STATE metrics recomputed; B44 still owns O13 event automation.
- MERGE GUARD: no hourly merge was attempted; validated lanes await interactive integration. Final status.sh HEALTHY; no autonomy/revive/* source was edited on main, so no install/tag refresh is required.

### Previous handoff — 20261128T180000 B43 + B42 validated in lanes (finalization)
- STARTUP/RECOVERY: 20261128T170000 had no `ended` line and runs.jsonl recorded rc=124 after 3000 s; no newer crashes.json entries; STOP absent; status.sh HEALTHY with timer/cron active.
- B43 COMPLETE IN LANE: `lane/ledger-finalization` commit b3c14d4 is clean; full gate PASS with 68 tests. L6 executed against current main STATE.md after this run's `ended` line: 4/7=0.571, with three pending compact hourly runs (the ended-line metric records the pre-finalization 0.429). Awaiting interactive merge.
- B42 COMPLETE IN LANE: `lane/operator-corrections` commit a840039 is clean; full gate PASS with 71 tests; package drift check PASS. CLI init/log/measure executed in an isolated fixture, then the real source was initialized. Live O9=0.0 with zero fabricated corrections; observation window is explicitly short. Awaiting interactive merge.
- NEW CANDIDATE O12 validated_lane_merge_queue: one-off BACKLOG + lane.sh audit measured 9 clean validated unmerged lanes at 23:31Z; definition and automation path are in METRICS.md.
- INTEGRATION WARNING: B24, B43, and B42 overlap in metrics.py, registry/table tests, and generated skill files. Interactive merge must retain B24 O10 telemetry plus B42 explicit O9 events and B43 L6, then fix combined table/registry counts and re-gate; these independent green gates do not prove the combined stack green.
- MAIN VERIFIED: existing 11 STATE metrics recomputed with metrics.py; no autonomy/revive/* source edited, so no install/tag refresh is required. Hourly merge prohibition remains in force.

### Previous handoff — 20261128T170000 B24 abnormal-run recovery (checkpoint 2026-11-28T22:09Z)
- STARTUP/RECOVERY: 20261128T160000 had no ended line and runs.jsonl records rc=124 after 3000 s; no newer crashes.json entries; STOP absent; status.sh HEALTHY with timer/cron active.
- B24 RECOVERED AND GATED: failed child b0ffa5f7 had committed 117053f before disappearing. Parent executed 69 focused tests, real O9/O10 collectors, and the full 94-test gate: PASS. O10=25.02 requests/commit over 15 measured runs; O9 remains unmeasured because STOP-path tests are not correction events. B42 now owns the missing explicit event source.
- CURRENT IMPLEMENTATION: B43 `lane/ledger-finalization`, parent-owned, automates L6 from hourly began/ended IDs with regression fixtures and live measurement.
- INHERITED HANDOFF: B41 and B23 are complete in lanes. No hourly merge will be attempted; validated work remains queued for an interactive merge.
- METRICS: B24 moved O10/O6; B43 targets L6/O6/L4. All final main values will be recomputed from real data.

### Previous handoff — 20261128T160000 finalization checkpoint (2026-11-28T21:44Z)
- STARTUP/RECOVERY: prior run had a matching ended line; no newer crashes.json entries; STOP absent; status.sh HEALTHY with timer/cron active. Main baseline: 62 pytest PASS; package test FAIL reproduced (drift, models.conf, `@@` metrics.py placeholder), owned by B40.
- B41 COMPLETE IN LANE: `lane/budget-latest-ordering` commit 701f7ef fixes L4 latest timestamp ordering + exact-tie determinism. Executed 64 pytest and full lane gate PASS. Live lane L4 latest=1.0 (main collector remains stale at 0.149 until merge). Awaiting interactive merge.
- B23 CHILD COMPLETE: `lane/child-deadlines` commit 445163c adds validated retry/deadline settings, bounded stall helper, contract, 26 focused checks, docs and generated skill files. Executed 62 pytest + focused checks + lane tests PASS. Full gate FAIL is the same package failure reproduced on main, not a claimed pass. Known limitation: retry bound applies to async children; no per-launch piRetry override exists.
- B24 LIVE AT HANDOFF: `lane/run-telemetry`, child b0ffa5f7-881f-4ff9-b4a3-a13fcb50b52c, active one minute before 21:42Z status check with 233K child context; steered at finalization to stop new work and commit only validated changes. Do not write this lane. Next parent must inspect native completion/output, then gate if committed.
- NEW CANDIDATE L6 ledger_finalization_rate: measured by executed one-off parser at 3/5=0.60 for compact hourly IDs currently in the run log; definition/source/automation path recorded in METRICS.md.
- MERGE GUARD: no lane was merged from this hourly process. Existing validation-stack, O11/B37/B16 lanes still await interactive merge.

### Previous handoff — 20261128T120000 hourly recovery (finalized 2026-11-28T17:45Z)
- LANDED IN LANES, NOT MAIN: B8 `lane/task-queue-integration` gate PASS (78 tests); B40 `lane/package-drift-fix` gate PASS (62 pytest + package/lane shell tests). B40 fixes nondeterministic timestamp drift and false `@@` placeholder failures; its two timestamp generations + `--check` executed successfully.
- B33 `lane/lane-leases-integration`: test_lane.sh PASS; original gate failed only on pre-existing package drift, which B40 fixes. Re-gate after B40 merges.
- ACTIVE AT HANDOFF: workflow c900a4a6-7aa1-451b-98ca-8a930d40f335. B34 child dd0e802d-af45-4f70-9464-ef2c8f05f5e3 owns `lane/gates-small-integration` (HEAD 94bf347, clean at 17:44); B38 child 9afb4898-0241-48c5-8b80-55cbc46c70cc owns `lane/b38-live-config-invariance` (uncommitted changes at 17:44). Investigate their status/output before any write; do not write either live lane.
- MERGE BLOCKER: normal `bash autonomy/lane.sh merge task-queue-integration` was executed and REFUSED by `in_hourly_run` (parent cmdline contains sc-revive). Do not bypass with wrapper/unset tricks. An interactive parent must run gate+merge for B40, B8, then B33/B34/B38 as they go green; reconcile BACKLOG afterward.
- MAIN VERIFIED: status.sh HEALTHY at 17:44Z; metrics recomputed at 17:44Z. Main package test remains red until B40 merges. This run used >70% budget (finalization began at 17:44Z).
- NEXT: recover/complete c900a4a6; interactive merge B40 + B8; re-gate B33; then B34/B38. Original superseded lanes remain for audit and should be cleaned only after integrations land.

### Previous operator-session handoff (2026-11-28 ~11:35 EST; historical context)
- RUNNING: fix-up wave 2, workflow fac0b3ba (nim-patcher, 15–20 min boxes): B34 lane/gates-small (baseline gate; `clean` after a
  baseline run must remove branch+worktree), B33 lane/lane-leases (per-worktree hooksPath, fail-open unknown owner, never the
  common .git/hooks), B8 lane/task-queue (16/16 tests + docs/QUEUE-INTEGRATION.md). Their completion wakes this session.
- ON EACH WAKE: in the lane: tests green AND committed (a tail line 'nothing to commit' or a red test = not done) → on main
  (lock free: `flock -n ~/.local/share/sc-revive/run.lock -c true`): `bash autonomy/lane.sh gate <id>` → `merge` → `clean`;
  then `python3 -m pytest autonomy/tests -q` ≥62 green and `bash autonomy/package_skill.sh --check` OK (regenerate if a
  skill source changed: `bash autonomy/package_skill.sh`, commit). Never merge red; checkpoint (commit WIP) and relaunch a fix-up.
- DO NOT: run `autonomy/revive/install.sh` from any lane (B38 guard: refused unless --dry-run/NO_SYSTEMD); apply
  lane/skill-relocation's revive/* (superseded by main's first-pass B17b; branch kept only for test_relocation.sh, which
  needs live-config byte-identity checks before it ever runs again); edit autonomy/revive/* from inside a running instance.
- REMAINERS: B38 tests (md5 of ~/.config/sc-revive/*, the two units, `crontab -l` before/after any install/test); BRIEF rule
  "never edit the kit from inside a run" (kit change: lane → parent apply → install.sh → tag); B17b test salvage; B34/B33/B8
  merges; L5 ≤7-day alert wiring in status.sh (kit); B13 governor; B32 routing eval (nim-coder now defaults to Step 5).
- AWAITING OPERATOR: alert channel (alerts default to ~/nim-watch/webhook — confirm); GOVERNANCE patch
  (autonomy/docs/GOVERNANCE.proposed.patch, 20 findings — approval required per G46; also strip trailing whitespace to pass
  the gate); legacy MDD supervisor stopped 2026-11-28 (reversible: systemctl --user enable --now mdd-supervisor.service).
- HOURLY RUNS: next 12:00 EST. The 10:00 and 11:00 runs left NO ledger entries (incident, see lessons) → L1 will show a gap;
  the 11:13 alert was the first real external alert. Budget floor (BRIEF step 11) held at 56% on the 09:00 run.
- OPERATOR DECISIONS 2026-11-28 ~11:50 EST: hard context limit 400K (warn 300K) via autonomy/context_guard.sh (BRIEF step 11 +
  AGENTS.md); orchestrator = nvidia-nim/moonshotai/kimi-k3.1-pro:high (first candidate in models.conf; Ultra then zai/glm-5.4
  fallback). VERIFY on the 12:00 run: ledger `used` must be kimi (not the nano smoke line); if a Kimi run ends rc=0 with
  progress=false twice in a row, swap Kimi and Ultra in models.conf (kit change → install.sh) and record it as R1/R2 evidence.
- This interactive session ENDED deliberately at 378K tokens (94% of 400K) per the operator's rule. New session: read this
  handoff, run status.sh, then continue with the RUNNING items above. B39 (queued, not started): a pi extension that prints a
  visible banner in the TUI when usage ≥75% of CONTEXT_LIMIT (hook on assistant turn end; read message.usage.totalTokens).
- MEASURES NOW LIVE: L1–L5, P1–P3 (P2s substantive=0.73, P3 median 2 files), O6 via registry; research yield 24/40 at acceptance.
- CONCURRENCY CAP in practice: ≤5 children; models that finish: nim-patcher, nim-planner, nim-research, nim-review,
  nim-coder(Step 5). Mistral: retired. Steer early or not at all. Mark BACKLOG in-flight BEFORE launching lanes.
## next (top first)
1. Implement B51 aggregate research+runtime credit circuit breaker; no model-backed tooling rounds until its cap fixture blocks the next launch.
2. INTERACTIVE MERGE: tooling-bakeoff 5fed058, evidence-tooling d1c675d after baseline repair, strategic-timeline 51748dd, then validation-stack B40/B41/B24 and combined B42+B43; re-gate the integrated stack.
3. Run a fresh-budget matched canary: incumbent vs better-harness, Hamdi fallback, with fake/small-model fixtures first and quality before token/time savings.
4. INTERACTIVE MERGE: child-deadlines (re-gate), b2b-gated-latency, b37-review-reproduction, b16-research-triage, boot-stop-regression, and session-start-liveness-doc; implement B46 O12 automation.
5. From 2026-11-30 at 09:00 local, run B47 every morning without displacing roadmap work; apply B48's evidence and I1–I6 to the next improvement.
6. Apply B23's proposed BRIEF patch only on main after its lane lands, regenerate package, then execute required revival validation + committed install.
7. Execute the strategic timeline's 24/72-hour reliability window and separate PRD-B MDD metric-gaming demonstration.
8. Refine B50 with scenario/holdout manifests and valid scored imports, then execute SC-1 using the generated SQLite evidence layer; B6 remains blocked per G46.

## lessons (evidence-backed)
- 2026-11-29T12:15Z CREDIT CARD: symptom=43 requests/912,398 reported total tokens for three zero-artifact research timeouts plus one small scout report; cause=broad fresh-context workers and a cap that excluded reconnaissance; fix=stop launches, direct deterministic WAN/unit tools, select canary only from executed source tests, and require B51 aggregate research+runtime circuit breaker before more model rounds. Deadline-only controls are insufficient.
- 2026-11-29T12:40Z database validation: real import exposed 19/46 `status=ok` responses with `finish_reason=length`; generated SQLite now separates response completeness, cost validity, and judge validity. Seven focused tests pass; the full lane's sole failure is the legacy MDD metric test reproduced byte-for-byte on main, not an evidence-db regression.
- 2026-11-29T02:20Z SCOPE INCIDENT: symptom=14 unrelated machine peers received the strategic plan; cause=“all other agents” was incorrectly interpreted as machine-wide instead of repository-scoped; correction=operator explicitly prohibited it. Fix=hard cwd allowlist for unicast, generic broadcast prohibited, native owned children for fan-out, and no follow-up messages to out-of-scope recipients. External delivery ACKs were recorded as a scope failure, not success; O9 now includes the explicit correction.
- 2026-11-29T01:50Z validator card: symptom=three `git diff --check` trailing-whitespace failures; cause=Markdown hard-break spaces in the timeline header; fix=separate header lines and re-run lane gate PASS. Independent review then caught plan-level gate errors that formatting checks cannot: collectors and approvals must precede the dates that depend on them, and PRD-B MDD metric gaming is distinct from SC-4 evaluator validation.
- 2026-11-29T00:35Z: concurrent orchestrators need explicit ownership, not implicit last-writer behavior. The low-context run sent session/run-identified relinquish notices and preserved the other writer's B26/B25 work. A mesh delivery ACK was not a handoff; the later correlated terminal replies resolved the conflict and made O13 measurable at 1/1.
- 2026-11-28T23:31Z: independent green lanes are not a green integration. B42 and B43 each passed on main, while both change registry/table counts and generated metrics; B24 also owns the old O9 stub. The interactive merge must combine them deliberately and re-gate. O12 now counts the validated queue (9 lanes) so gated-but-unmerged work is visible as a bottleneck.
- 2026-11-28T23:29Z: O9 became measurable only after adding an explicit `source_initialized` marker and `operator_correction` events. The first real value is 0.0 since 23:29:50Z; STOP and run-exit records remain excluded. A one-minute denominator floor makes immediate fixture rates large but honest about the 0.001-day observation window.
- 2026-11-28T21:44Z: sorting one list and indexing another made L4 `latest` depend on ledger order. Existing newest-first fixtures hid it; oldest-first regression data reproduced stale 0.149 and the lane fix measured 1.0. Also, a lane with green focused tests is not gate-green when the inherited package test remains red.
- 2026-11-28T20:47Z: a latency metric with only pending samples must stay `unmeasured`, not zero. O11 reports pending wait separately and counts only the first `merge(lane/<id>)` at/after timestamped gate evidence; five fixtures cover deduplication, pending, mixed, early-merge, and missing-timestamp cases.
- Provider keys sourced from shell env (NVIDIA_NIM_API_KEY, OPENROUTER_API_KEY) do not exist under
  systemd or cron → those providers vanish → "No models match pattern" → rc=1 in 2 s. Fix: EnvironmentFile
  + try auth.json-backed providers first. Evidence: mdd cycle logs 2026-11-27/28.
- A loop that fails fast and alerts only into its own DB is indistinguishable from sleep (616 cycles
  ≈ 2 days). Fix: external alert (Mattermost), fail-streak counters, gap detection, visible ledger.
- "Verified" means executed under the real trigger environment (systemd-run), not from an interactive shell.
- Keep the LLM out of the trigger path: revival = dumb bash + systemd timer + cron; the agent only does work.
- Unit tests for metrics.py design-review fixes (28 tests covering URL handling, coverage denominator,
  whole-repo revive( scan, safe bool compare, goal_metrics_defined/mdd) all pass — validates the fixes
  independently of the runtime environment.
- Relocation-safe skill installer works: `mkdir /tmp/test && cd /tmp/test && git init && cp -r skill . && ./skill/install.sh` → HEALTHY status, timer enabled, cron line installed, manifest from revive-stable tag. Evidence: 2026-11-28T09:00Z test run.

## lessons (operator-session additions)
- 2026-11-28 ~08:40Z: nim-coder (Mistral Large 4 1T) produced ZERO files in 4 of 5 implementation/critic runs today (30-min timeouts,
  zero-output stall) while nim-patcher (Laguna), nim-planner (Step 5), nim-research (Kimi), nim-review (Ultra) all delivered.
  Interim routing: implementation lanes use nim-patcher for bounded edits or nim-coder with model override
  nvidia-nim/stepfun-ai/step-5-preview (B32 experiment) until the fixture eval (ROADMAP R1/R2) settles it. Steers queued
  mid-run were never consumed (children ended first) — steer early or not at all.

## lessons (operator-session additions)
- 2026-11-28 10:00–11:13 EST INCIDENT (self-inflicted, repaired): a relocation test/install run from INSIDE a lane worktree
  rewrote live config (unit WorkingDirectory/ExecStart, cron line, boot gate, manifest) with lane paths → the 11:00 run executed
  the lane's runner; separately the 10:00 run edited autonomy/revive/sc-revive.sh while that script was running it (bash reads
  scripts incrementally) → exit 2, no ledger entry. The alert path fired at 11:13 (first real external alert). Repair: re-run
  install.sh from main; tamper test on the live gate passed. Rules: kit edits only via lane + parent apply + install.sh, never
  from a running instance; never run install.sh from a lane against live config; md5-compare live config around any test.
- Process: every small lane today needed a checkpoint/finish pass; children do the work but skip the finish (tests green,
  commit). Steers queued mid-run are consumed only at turn boundaries — often too late. Mark BACKLOG items in-flight BEFORE
  launching lanes (B21 was duplicated by the hourly run). Fixture values leak into handoffs — re-run commands, don't trust numbers.

## blockers
- B51 is a hard prerequisite for further model-backed tooling comparisons: the research phase itself exceeded sane aggregate token cost. Runtime package performance remains unmeasured/inconclusive.
- Evidence-tooling's full gate is blocked by the legacy MDD supervisor test reproduced on unmodified main; its own 7 tests and real import/query pass. No interactive merge was attempted from this hourly-parent process.
- B45/B47 documents are reviewed and gated but not merged from this hourly-parent process. Until interactive merge, semantic-coercion agents must use lane HEAD 51748dd via the global ROADMAP. The earlier out-of-repository deliveries are an incident, not a valid distribution channel; no external follow-up is permitted.
- B25 `lane/session-start-liveness-doc` commit 8536616 is recorded in BACKLOG with documentation gate PASS at 00:40Z; its root-timer design is explicitly untested and the lane awaits interactive merge. The concurrent orchestrator has confirmed relinquishment and no live children.
- Nine clean validated lanes now await interactive merge, including B43 and B42. Hourly `lane.sh merge` remains prohibited. B24+B43+B42 have known metric/registry/generated-file overlaps; do not merge them mechanically without the combined re-gate described in `next`.
- lane.sh refuses all merges from an hourly run via `in_hourly_run`; B8 and B40 are gated but cannot land until an interactive parent merges them. Main package drift therefore remains red this run.
- Four clean gated lane groups await interactive merge: validation-stack, b2b-gated-latency, b37-review-reproduction, b16-research-triage. No live child owns them. Main's standalone package test remains red on the inherited `@@` placeholder issue until B40 lands.
- nim-* subagents pin `nvidia-nim/*` models; under systemd they resolve only if NVIDIA_NIM_API_KEY is in
  ~/.config/sc-revive/env (install.sh step 4 captures it when run from an interactive shell).
- A fleet child (nim-critic, Mistral Large 4) stalled 18 min with zero output: alive, idle, no children — consistent
  with piRetry exponential backoff (x2 up to 1h) on a failing provider call. Stopped by the parent 05:37Z and re-seated
  on nim-review. Lesson: children need a deadline; quiet + zero bytes + no CPU for >10 min = investigate, then act.
- Legacy MDD supervisor still failing every 5 min (operator decision pending: fix provider or stop).

## run log (append one began/ended pair per run; never edit older lines)
2026-11-28T13:00Z began: eighth unattended hourly run (08:00 EST) — B3 lane gate passed (worktree-helper), B4/B6 ready for merge, update STATE/BACKLOG, recompute metrics, begin B2 metrics-framework implementation in lane.
2026-11-28T13:15Z ended: B3 gate passed (lane.sh + test_lane.sh committed, gate ok), B4 roster-tools + B6 governance-review committed and ready for merge, STATE/BACKLOG updated, metrics recomputed (coverage=1.0, fail_streak=0, progress_ratio=0.31); B2 metrics-framework + B5 mdd-audit still need implementation; metrics: coverage=1.0 fail_streak=0 progress_ratio=0.31
2026-11-28T14:02Z began: ninth unattended hourly run (09:00 EST) — B18 stale metrics tests + gate baseline (28/28 tests pass), recompute metrics, verify liveness, update ledger.
2026-11-28T14:05Z ended: B18 done (tests aligned to current semantics, gate baseline established), STATE/BACKLOG updated, all 8 metrics from real data; status.sh HEALTHY; metrics: coverage=1.0 fail_streak=0 consecutive_healthy=7 progress_ratio=0.32
2026-11-28T14:10Z began: tenth run (interactive) — B2a metrics-framework lane gate passed (53 tests), merged to main; update STATE/BACKLOG with 10 metrics; verify liveness.
2026-11-28T14:20Z ended: B2a merged (registry.yaml + loader + L3 gap_max_24h + L4 budget_utilization + 25 tests); STATE/BACKLOG updated, 10 metrics from real data; status.sh HEALTHY; metrics: coverage=1.0 fail_streak=0 gap_max=73.0 budget_util=0.15 progress_ratio=0.32
2026-11-28T14:30Z began: eleventh run (interactive) — B2c metrics-history lane gate passed (62 tests), merged to main; history snapshots + trends (Δ24h/Δ7d) + 9 new tests; update STATE/BACKLOG.
2026-11-28T14:40Z ended: B2c merged (metrics_history.jsonl + compute_trends/format_trends + 9 tests); STATE/BACKLOG updated, 10 metrics from real data; status.sh HEALTHY; metrics: coverage=1.0 fail_streak=0 gap_max=73.0 budget_util=0.15 progress_ratio=0.32
2026-11-28T05:30Z began: interactive session — root-caused 616-cycle MDD failure; built revive kit v1 (ledger created).
2026-11-28T05:27Z ended: kit installed 05:14Z (timer next fire 06:00Z = 01:00 EST; cron line installed; keys captured).
  Verified by execution: smoke under systemd rc=0; STOP honored; overlap skipped; bogus provider skipped in 0s; bare cron env ok;
  timeout rc=124 at 60s -> failed run + exit 1, lock released, cron-path unit reaped; nvidia/nvidia-nim/openrouter all resolve under service env.
  Ledger entries before 05:27Z marked smoke/manual are these tests. First unattended hourly run: 06:00Z (01:00 EST) — verify it next run.
  Open: Mattermost alert path NOT posted today on purpose (wrong-channel incident 2026-11-25) — confirm webhook with operator.
2026-11-28T05:24Z began: create autonomy/metrics.py — compute metrics from runs.jsonl + git log; wire into status.sh.
2026-11-28T05:31Z ended: metrics.py created + wired into status.sh; all 7 metrics computed from real data (runs.jsonl, git log, heartbeat, crashes.json); new alert_path_healthy metric added; STATE.md table auto-updated; status.sh HEALTHY; metrics: coverage=0.21 fail_streak=0 progress_ratio=0.00.
2026-11-28T06:00Z began: first unattended hourly run (01:00 EST) — fix metrics.py design-review fixes; verify run completes; update STATE.md table with current metrics.
2026-11-28T06:04Z ended: metrics.py fixes applied (URL handling, coverage denominator=hours with attempts, whole-repo revive( scan, safe bool compare, computed goal_metrics_defined/mdd); STATE.md table updated from real data; status.sh HEALTHY; metrics: coverage=1.0 fail_streak=0 progress_ratio=0.06.
2026-11-28T02:00Z began: write unit tests for autonomy/metrics.py design-review fixes (5 fix areas).
2026-11-28T02:15Z ended: 28 unit tests created and passing (autonomy/tests/test_metrics.py); all 5 fix areas validated; STATE.md metrics table updated; status.sh HEALTHY; metrics: coverage=1.0 fail_streak=0 progress_ratio=0.12.
2026-11-28T07:00Z began: second unattended hourly run (02:00 EST) — continue autonomy kit work; verify run completes.
2026-11-28T07:18Z ended: run completed successfully; status.sh HEALTHY; metrics: coverage=1.0 fail_streak=0 progress_ratio=0.17.
2026-11-28T08:00Z began: third unattended hourly run (03:00 EST) — create GOVERNANCE.md rules document; update STATE.md metrics and run log.
2026-11-28T08:06Z ended: GOVERNANCE.md created (47 rules across 13 sections); first three unattended runs verified; STATE.md metrics recomputed; status.sh HEALTHY; metrics: coverage=1.0 fail_streak=0 progress_ratio=0.17.
2026-11-28T09:00Z began: fourth unattended hourly run (04:00 EST) — skill packaging: create SKILL.md + install.sh + relocation test.
2026-11-28T09:05Z ended: autonomy/skill/ created with SKILL.md, install.sh, all runtime files; relocation test passed (fresh dir → HEALTHY); STATE.md updated; status.sh HEALTHY; metrics: coverage=1.0 fail_streak=0 progress_ratio=0.21.
2026-11-28T10:00Z began: fifth unattended hourly run (05:00 EST) — recompute metrics from real data, verify liveness, update ledger, commit progress.
2026-11-28T10:03Z ended: STATE.md metrics recomputed from real data (runs.jsonl, git log); status.sh HEALTHY; 5th consecutive unattended HEALTHY run; metrics: coverage=1.0 fail_streak=0 progress_ratio=0.25.
2026-11-28T11:00Z began: sixth unattended hourly run (06:00 EST) — fix MDD supervisor metric source, add consecutive_healthy_runs metric (G44 gate tracking), recompute all metrics, verify liveness, update ledger, commit progress.
2026-11-28T11:06Z ended: MDD supervisor metric now measured (0/286 cycles ok, 0.00 success rate); new consecutive_healthy_runs metric tracks G44 gate (5/7); all 8 metrics from real data; status.sh HEALTHY; metrics: coverage=1.0 fail_streak=0 consecutive_healthy=5.
2026-11-28T12:00Z began: seventh unattended hourly run (07:00 EST) — recompute metrics, verify liveness, complete 7th consecutive HEALTHY run for G44 gate, update ledger, commit progress.
2026-11-28T12:03Z ended: 7th consecutive HEALTHY unattended run — G44 gate SATISFIED (7/7 HEALTHY, 7/3 progress); all 8 metrics from real data; status.sh HEALTHY; metrics: coverage=1.0 fail_streak=0 consecutive_healthy=7 progress_ratio=0.32
2026-11-28T15:00Z began: twelfth run (10:00 EST) — B17b skill packaging v2: apply relocatable kit changes to revive/ (boot.sh KIT_REL, install.sh --dry-run + isolated smoke + kit_rel manifest), regenerate skill/, run relocation tests (dry-run + isolated smoke + fresh repo install); B21 auth_expiry_days (L5) metric: add compute_auth_expiry_days() to metrics.py, registry.yaml entry status=automated, update tests; B31 smoke on cheap model: models.conf adds nemotron-3-nano smoke probe, sc-revive.sh uses it exclusively for SC_REVIVE_SMOKE=1.
2026-11-28T15:38Z ended: B17b + B21 + B31 completed — skill/ byte-identical to generation (package_skill.sh --check passes), relocation tests pass; L5 auth_expiry_days metric automated (reads auth.json expiry, 9.4 days across 1 provider); B31 smoke probe uses nemotron-3-nano; 62 tests pass; status.sh HEALTHY; metrics: coverage=1.0 fail_streak=0 gap_max=73.0 budget_util=0.19 progress_ratio=0.33 auth_expiry=9.4
20261128T120000 began: recover fix-up workflow fac0b3ba; B33/B8 children completed and their tests pass, B34 timed out; salvage substantive work onto main-based lanes, gate/merge if permitted, recompute metrics, verify liveness.
20261128T120000 ended: recovered B33/B8 into clean integration lanes; B8 gate PASS (78 tests); new B40 package-drift fix gate PASS (62 tests + deterministic check); B34/B38 children active at handoff; merge refused inside hourly run; status HEALTHY; metrics: coverage=1.0 fail_streak=0 progress_ratio=0.28
20261128T130000 began: recover killed workflow c900a4a6; B38 child completed and committed 774a68c, B34 child failed at parental kill but committed 94bf347; review/gate both plus B33, preserve validated lanes for interactive merge, then implement highest-value open item; verify metrics and liveness.
20261128T130000 ended: abnormal wrapper timeout rc=124 after substantive lane commits; recovery resumed at 20261128T140000 from the validation-stack checkpoint.
20261128T140000 began: recover validation-stack, execute its full validation and gate without merging, then continue with the highest-value open BACKLOG item; verify metrics and liveness.
20261128T150000 began: recover the rc=124 O11 slice, implement and measure gated_to_merge_latency in the existing clean B2b lane, gate without hourly merge, then continue with open measurable work; verify metrics and liveness.
20261128T150000 ended: O11 collector committed and gate PASS (67 tests; real median unmeasured, one gated lane pending 92.9 min); B37 and B16 lanes gate PASS; B5 audit closed with 15/15 legacy tests and 20 evidenced verdicts; status HEALTHY; metrics: coverage=0.79 fail_streak=3 progress_ratio=0.33
20261128T160000 began: recover clean ledger state, verify liveness, implement B23 child deadlines/retry bounds in a dedicated lane, validate and gate it, then continue open work through at least 70% budget.
20261128T170000 began: recover the rc=124 finalization timeout and failed B24 child; review/test/commit its existing telemetry lane, automate the next highest-value metric if time permits, recompute all metrics, verify liveness, and externalize before the wrapper deadline.
20261128T180000 began: recover B43 ledger-finalization, execute its tests and gate, continue the highest-value open metric work, recompute all metrics, verify liveness, and externalize before the wrapper deadline.
20261128T180000 ended: recovered B43 (68-test gate PASS) and completed B42 explicit O9 events (71-test gate PASS + real source initialized); added O12 merge-queue metric; status HEALTHY; metrics: L6=0.429 O9=0.0 O12=9
20261128T190000 began: verify the existing B26 boot-time STOP behavior with an isolated regression in a dedicated lane, gate it without merging, then continue with the highest-value open implementable item; recompute metrics and verify liveness.
20261128T190000 ended: B26 6/6 STOP regression assertions PASS (full gate blocked only by reproduced B40 package drift); persisted low-context orchestrator ownership rule and measured its explicit O9 correction; B25 docs lane preserved in flight; O13 conflict metric candidate added, unmeasured pending peer handoff; status HEALTHY; metrics: coverage=0.67 O9=24.264 L3=434.92
20261128T190000 handoff-confirmed: correlated peer replies relinquished main/ledger/orchestration with no active children; B24/B25 artifacts preserved; O13 manually measured 1/1=1.0 and conflict blocker cleared.
20261129T013100Z began (interactive): create and distribute B45 strategic timeline connecting autonomy, semantic-coercion product milestones, and continuous self-improvement.
20261129T013100Z ended: B45 strategic timeline committed in lane a298ab0 and gate PASS after independent 10-finding review corrections; linked from global AGENTS/ROADMAP and delivered to 14/14 online peers; awaiting interactive merge; status HEALTHY; metrics: O13=1.0 delivery=14/14 gate=PASS
20261129T022503Z began: record operator repository-scope correction and add B47 daily morning self-improvement ritual plus B48 package bake-off without further external contact.
20261129T022503Z ended: hard repository-only messaging boundary persisted; external messaging stopped with no corrective follow-ups; B47 152-line ritual + B48 matched two-round package evaluation committed at lane 51748dd and gate PASS; I1–I5 defined/unmeasured pending first morning; metrics: O9=18.059 I1=unmeasured gate=PASS
20261129T115948Z began: select subagent and communication tooling with bounded native research and measured fixtures, then refine SC evidence storage and reusable tools; latest credit-scope correction logged (O9=5.772 over 0.520 days).
20261129T115948Z ended: B48/B49 initial selections committed 5fed058 gate PASS (better canary 1563 PASS/7 skip, Hamdi fallback 62 PASS, incumbent retained; runtime inconclusive); B50 SQLite registry committed d1c675d with 7/7 focused tests and real 15/46/7 import-query; B51 credit breaker required after 43-request/912,398-token research failure; metrics: I6=912398 valid_cost_runs=27/46 tools=7