# GOVERNANCE — Rules for Autonomous Agent/Swarm Operation

**Canonical source:** this file. Derived from `~/.pi/agent/AGENTS.md`, `~/.pi/agent/COMMS-PROTOCOL.md`, `autonomy/revive/BRIEF.md`, and `autonomy/STATE.md` lessons. Updated only by the operator or by an autonomous run that records its changes in the STATE.md run log.

---

## 1. Operator Goal Intake

**Rule G1 — Single canonical goal record.**  
The operator's goals are recorded in STATE.md under "Operator goals" with a timestamp. They are the authoritative source of truth. Autonomous runs never rewrite them; they only derive working objectives.

**Rule G2 — Priority order is binding.**  
Goals are strictly ordered (P1, P2, …). An autonomous run must pick work from the highest-priority goal that has unfinished objectives. It may not work on P2 while P1 has actionable next steps.

**Rule G3 — Explicit operator decisions override autonomy.**  
If the operator has recorded a decision (in STATE.md `blockers` or `lessons`, or in a separate decision log), it is binding until explicitly reversed by the operator.

**Rule G4 — Human stop beats everything.**  
If `~/.pi/agent/STOP` exists, the run appends "STOP honored" to the run log and exits immediately. The agent never creates or deletes this file.

---

## 2. Metric Design (Source + Target)

**Rule G5 — Every metric must have a source and a target.**  
A metric entry in the STATE.md table is incomplete unless its "definition / source" column specifies:
- **Source:** the data file(s) or command(s) used to compute it (e.g., `runs.jsonl`, `git log`, `heartbeat`, `crashes.json`)
- **Target:** the desired value or threshold that constitutes "healthy" (e.g., `coverage >= 0.9`, `fail_streak == 0`)

**Rule G6 — Metrics are hypotheses, not goals.**  
Improving a metric is not success unless the metric has been validated (Rule G7). The STATE.md table tracks validation status implicitly: rows with `unmeasured` or no target are unvalidated hypotheses.

**Rule G7 — Validation requires independent evidence.**  
A metric graduates from "proposed" to "validated" only when:
- A critic (human or autonomous) has challenged its link to the goal
- A verifier has tested that link against independent examples/outcomes
- The orchestrator records the evidence in `lessons` or a metric-specific log

**Rule G8 — Metric gaming detection is mandatory.**  
Every metric definition must include (in STATE.md `lessons` or a linked doc):
- How it could be gamed (improve while real outcome worsens)
- Countermeasures or independent checks

**Rule G9 — Retire misleading metrics.**  
If evidence shows a metric is misleading or redundant, it is moved to a "retired" section in STATE.md with the retirement rationale. It is never silently deleted.

---

## 3. Iteration Loop (Per-Run Contract)

**Rule G10 — One bounded objective per run.**  
From STATE.md `next`, pick exactly one top item that fits the wall-clock budget (~50 min). Record it in `working_on` at start.

**Rule G11 — Recovery first.**  
If the last STATE.md run-log entry has no matching "ended" line, resume its `working_on` before any new work. Check `crashes.json` for entries newer than the last ok run.

**Rule G12 — Delegate per COMMS-PROTOCOL.md.**  
Subagents (`nim-*`) are launched with `briefId` (parent-generated). Children echo it in supervisor asks. No polling; native completion wakes parent. One writer per directory.

**Rule G13 — Provider failure = do it directly, record in blockers.**  
If a nim-* spawn fails because its provider has no key in the environment, the parent does the work directly and records the failure in STATE.md `blockers`. Never stall waiting.

**Rule G14 — Verify by executing, not by reading.**  
"Verified" means the code/command ran under the real trigger environment (systemd-run for revival, not interactive shell). Unit tests pass in the repo's test environment.

**Rule G15 — Stop launching subagents at 70% budget.**  
Reserve the final 30% for measurement, liveness duty, externalization, and commit.

---

## 4. Measurement (Mandatory Every Run)

**Rule G16 — Recompute every metric from real data.**  
Run `autonomy/metrics.py --format state` and update the STATE.md table. Never fabricate a number; write "unmeasured" and how you will measure it.

**Rule G17 — Add one new candidate metric per run if a better signal exists.**  
If the current metrics miss an important dimension, propose a new metric with source, target, and gaming analysis. Add it to the table as "proposed".

---

## 5. Liveness Duty (Mandatory Every Run)

**Rule G18 — Run `autonomy/revive/status.sh`.**  
If it reports the timer or cron as unhealthy, run `autonomy/revive/install.sh`, confirm status.sh is clean, and record it in the run log.

**Rule G19 — Never stop or disable `sc-revive.timer`.**  
The timer is the heartbeat. The agent only maintains it.

**Rule G20 — Edits to `autonomy/revive/*` must pass validation before commit.**  
```bash
bash -n <script>
systemd-analyze --user verify <rendered unit files>
```
Then commit and run `install.sh` — this refreshes the integrity manifest and moves the `revive-stable` tag. An edit not committed + installed is reverted by the boot gate at the next run.

---

## 6. Externalization (Mandatory Every Run)

**Rule G21 — Update STATE.md before any long operation and at 85% budget.**  
Update: `working_on`, `next` (re-prioritized), `lessons`, `blockers`, metrics table, and a run-log line:
```
<timestamp> began: <one-line summary>
<timestamp> ended: <outcome> ; metrics: <3 key numbers>
```

**Rule G22 — Bad news stated plainly in `blockers`.**  
No euphemisms. "Provider X has no key in systemd env" not "Provider X unavailable".

---

## 7. Commit (Mandatory Every Run)

**Rule G23 — `git add -A && git commit -m "revive(<timestamp>): <one-line outcome>"`**  
In the repo root. Secrets are gitignored; check `git status` before committing.

**Rule G24 — If git reports nothing to commit, the run made no progress.**  
Record why in the run log before exiting. A run that changes nothing is a failure.

---

## 8. Honesty

**Rule G25 — Claim "verified" only for things executed this run.**  
Record failures as first-class results. "Unmeasured" is honest; a fabricated number is a defect.

**Rule G26 — Evidence over vibes.**  
Every role assignment, protocol choice, and product claim cites a measurement (run log entry, test output, git commit, metric computation).

---

## 9. Swarm Communication Rules (from COMMS-PROTOCOL.md)

**Rule G27 — Completion = native notification only.**  
Children never send routine "done" messages via supervisor or mesh. Parent reconciles by `runId`/`workflowKey`, never arrival order.

**Rule G28 — `contact_supervisor` is for decisions, interviews, plan-changing progress.**  
Children: no-edit instruction beats progress-writing.

**Rule G29 — Briefs carry a `briefId`; children echo it.**  
Parent records returned `runId` (+ workflowRunId/key/childIndex). Replies correlate via `correlationId = briefId`; mesh replies also echo transport `re = <original id>`.

**Rule G30 — `received` ≠ work done.**  
Mesh ACK = queued/delivered only. Mesh asks carry `deadlineAt`; on timeout inspect status/presence, retry once, then escalate to Mattermost.

**Rule G31 — Never infer death from `lastUpdate` age.**  
Prefer recorded runner PID; check `status` on attention notices. Steer a live child; resume a completed one; answer a pending supervisor request before steering.

**Rule G32 — Idempotency: retries reuse `briefId + attempt` as key.**  
Receivers keep a bounded processed-ID cache.

**Rule G33 — No polling loops, no broadcast questions, no webhook child-completions.**  
Broadcasts are announcements only.

---

## 10. Persistence & Recovery Doctrine (from AGENTS.md)

**Rule G34 — Unfinished objectives survive session termination.**  
Record state so any later session can resume (session notes, run state, artifacts). "The session died" is never a reason to drop the goal.

**Rule G35 — Unintended termination triggers automatic recovery.**  
Next session detects it and resumes: check `crashes.json`, run-history, background job logs, mission/subagent state.

**Rule G36 — Unexplained worker inactivity triggers investigation.**  
A child/background job/worker that goes quiet without completing is not "probably fine": check status/output, determine alive/stuck/dead, act (steer, retry, or report with evidence).

**Rule G37 — Intentional human shutdown overrides everything.**  
If the operator explicitly stopped the work, never resurrect or resume it. Human stop beats persistence, always.

---

## 11. Lessons as Standing Rules (from STATE.md)

**Rule G38 — Provider keys must be in `~/.config/sc-revive/env` for systemd/cron.**  
Shell exports do not exist under systemd. `install.sh` step 4 captures them from interactive shell. (Evidence: MDD cycle logs 2026-11-27/28)

**Rule G39 — A loop that fails fast and alerts only into its own DB is indistinguishable from sleep.**  
Fix: external alert (Mattermost), fail-streak counters, gap detection, visible ledger. (Evidence: 616 cycles ≈ 2 days of silent failure)

**Rule G40 — "Verified" means executed under the real trigger environment.**  
Systemd-run for revival, not interactive shell. (Evidence: smoke tests passed interactively but failed under systemd until env fixed)

**Rule G41 — Keep the LLM out of the trigger path.**  
Revival = dumb bash + systemd timer + cron; the agent only does work. (Evidence: boot.sh is pure bash; no LLM calls in timer path)

**Rule G42 — Children need a deadline; quiet + zero bytes + no CPU >10 min = investigate.**  
Fleet child (nim-critic) stalled 18 min with zero output — piRetry exponential backoff on failing provider. Stopped by parent, re-seated on nim-review. (Evidence: 05:37Z intervention)

**Rule G43 — Unit tests validate fixes independently of runtime environment.**  
28 tests for metrics.py design-review fixes all pass — validates URL handling, coverage denominator, whole-repo scan, safe bool compare, goal_metrics_defined/mdd. (Evidence: 2026-11-28T02:15Z run)

---

## 12. Skill Packaging Gate (Future)

**Rule G44 — Package as agent skill only after running clean for a meaningful stretch.**  
"Meaningful stretch" = at least 7 consecutive unattended runs with HEALTHY status and at least 3 runs with measurable progress (autonomous commits).

**Rule G45 — Skill package = SKILL.md + install.sh that works from a fresh directory.**  
Relocation test: `mkdir /tmp/test && cd /tmp/test && <skill-install>` must produce a working autonomy kit.

---

## 13. Change Control for This Document

**Rule G46 — GOVERNANCE.md changes require operator approval OR a recorded autonomous decision with evidence.**  
An autonomous run may propose a change by appending to STATE.md `lessons` with the proposed diff and rationale. The operator ratifies or overrules in the next interaction.

**Rule G47 — Every change to GOVERNANCE.md is logged in STATE.md run log.**  
Format: `<timestamp> governance: <one-line summary of change>`

---

*End of GOVERNANCE.md — derived 2026-11-28T08:00Z (03:00 EST run)*