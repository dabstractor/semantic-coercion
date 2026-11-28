# GOVERNANCE.md Review — autonomy/docs/GOVERNANCE-REVIEW.md

**Source commit:** lane/governance-review HEAD (before edits)  
**Review date:** 2026-11-28  
**Method:** Full cross-reference against AGENTS.md, COMMS-PROTOCOL.md, BRIEF.md, BACKLOG.md, METRICS.md, README.md, STATE.md

---

## Findings Summary

| Severity | Count |
|---|---|
| CRITICAL | 3 |
| HIGH | 5 |
| MEDIUM | 8 |
| LOW | 4 |
| **Total** | **20** |

---

## Numbered Findings

### F1 — CRITICAL — G10 contradicts "never idle" doctrine
**Rule:** G10 — "One bounded objective per run. From STATE.md `next`, pick exactly one top item that fits the wall-clock budget (~50 min)."
**Problem:** AGENTS.md §Operating doctrine: "If your objective finishes with budget left, pull the next BACKLOG item and start it. Do not end a run with unused budget unless the operator STOP file exists." BRIEF.md step 11: "If your objective is done with budget left, pull the next BACKLOG item and start it." G10 locks the run to a single objective, creating early exits with unused budget.
**Replacement text for G10:**
> **Rule G10 — One objective at a time; pull the next when done early.**  
> From BACKLOG.md (not STATE.md `next`), pick the top open, not-in-flight item that fits the remaining budget. Record it in `working_on` at start. If the objective completes with budget remaining, pull the next BACKLOG item and continue. Do not exit with unused budget unless `~/.pi/agent/STOP` exists.

---

### F2 — CRITICAL — G10 sources from STATE.md `next` instead of BACKLOG.md
**Rule:** G10 — "From STATE.md `next`, pick exactly one top item..."
**Problem:** BRIEF.md step 4: "PICK from autonomy/BACKLOG.md (not STATE.md `next`): the top item that is open, NOT in-flight..." STATE.md `next` is a derived/re-prioritized view; BACKLOG.md is the canonical ordered list. Using STATE.md `next` as the pick source decouples work selection from the single source of truth.
**Fix:** Addressed in F1 replacement text (source changed to BACKLOG.md).

---

### F3 — CRITICAL — Missing "metrics-first" gate (nothing built before metric named in METRICS.md)
**Rule:** G5 requires source+target per metric, but no rule enforces "name the metric before building."
**Problem:** AGENTS.md §Operating doctrine: "Metrics first. Nothing is built before the metric it moves is named in METRICS.md (question, formula, source, collector, target); nothing is done until that metric is measured from real data." BRIEF.md step 4: "Moves: METRICS.md" and step 11: "Metrics first: every piece of work names the metric it moves (METRICS.md) and records the measured value." GOVERNANCE has no gate preventing implementation before metric definition.
**New rule to append (G48):**
> **Rule G48 — Metrics-first gate: no implementation before metric definition.**  
> Before any file-writing work begins, the BACKLOG item must name at least one METRICS.md `id` it moves, and that metric must have `status: defined` or `automated` (i.e., question, formula, source, collector, target all filled). If the metric is `idea`, the run must define it first (promote to `defined`) before implementation. Record the metric id in STATE.md `working_on` alongside the BACKLOG item.

---

### F4 — HIGH — Missing "research swarm when backlog has <3 implementable items"
**Rule:** None.
**Problem:** AGENTS.md: "If BACKLOG has fewer than 3 open implementable items, spend the remaining budget on a research swarm... until it lands: 3 nim-research/nim-scout children with different lenses writing evidence-backed items into BACKLOG." BRIEF.md step 11: same. BACKLOG.md header: "Fewer than 3 open implementable items → run a research swarm (B10 protocol) to refill it." GOVERNANCE has no rule triggering this.
**New rule to append (G49):**
> **Rule G49 — Research swarm trigger at low backlog depth.**  
> At the start of every run (after recovery), count open, not-in-flight, implementable items in BACKLOG.md. If fewer than 3, the run must launch a research swarm per BRIEF.md step 11 / BACKLOG B10: at least 3 nim-research/nim-scout children with distinct lenses (internal evidence, OSS/competitor, academic, failure/risk, cost/effort) writing evidence-backed items to BACKLOG.md. This swarm work counts toward the run's budget and metrics.

---

### F5 — HIGH — Missing "work-tree lanes: one writer per work tree, parent-only integration"
**Rule:** G12 says "One writer per directory" but does not mandate git worktrees or forbid editing main while a lane is open.
**Problem:** BRIEF.md step 4: "Implementation that writes files goes in its own work-tree lane: `git worktree add ../semantic-coercion-<id> -b lane/<id>` — never edit main while a lane is open." BACKLOG.md items B2–B6 show `status: in-flight(lane/...)`. GOVERNANCE lacks the explicit work-tree mandate and the "never edit main while a lane is open" prohibition.
**New rule to append (G50):**
> **Rule G50 — Work-tree lanes mandatory for file-writing work; main is frozen while lanes are open.**  
> Any BACKLOG item that writes files must be implemented in a dedicated git worktree: `git worktree add ../<repo>-<id> -b lane/<id>`. The parent (orchestrator) is the only entity that merges lanes to main, and only after the lane passes its validator gate. While a lane worktree exists for a BACKLOG item, no run may edit the main worktree for that item's scope. Violations are recorded in STATE.md `blockers`.

---

### F6 — HIGH — Missing "record, don't remember" as explicit rule
**Rule:** G34–G37 cover persistence but not the proactive doctrine.
**Problem:** AGENTS.md §Operating doctrine: "Record, don't remember. State, lessons, and ideas live in files (STATE.md, BACKLOG.md, METRICS.md), never only in a session." GOVERNANCE treats recording as a consequence of other rules (G21, G16) but never states it as a standalone principle that overrides in-session memory.
**New rule to append (G51):**
> **Rule G51 — Record, don't remember: durable files are the only memory.**  
> No run may rely on session context, LLM context window, or unwritten intent to carry state across invocations. Every decision, lesson, idea, metric value, and work assignment must be written to STATE.md, BACKLOG.md, METRICS.md, or a run-log line before the run ends. If it isn't written, it didn't happen.

---

### F7 — HIGH — G4 and G37 are duplicates (both: human stop beats everything)
**Rule:** G4 — "Human stop beats everything." / G37 — "Intentional human shutdown overrides everything. Human stop beats persistence, always."
**Problem:** Duplicate rule with same intent. G4 is in §1 Operator Goal Intake; G37 is in §10 Persistence & Recovery. Keep one, reference the other.
**Fix:** Delete G37; add cross-reference in G4: "(See also G37 in §10 — same rule, persistence context.)" Renumber subsequent rules in §10 (G38→G37, G39→G38, etc.) or mark G37 as "RESERVED (duplicate of G4)" to keep numbering stable per instructions.

---

### F8 — MEDIUM — G14 and G40 are duplicates ("verified" = executed under real trigger)
**Rule:** G14 — "Verify by executing, not by reading. 'Verified' means the code/command ran under the real trigger environment (systemd-run for revival, not interactive shell)." G40 — '"Verified" means executed under the real trigger environment. Systemd-run for revival, not interactive shell.'
**Problem:** Same rule in two sections (§3 and §11). Keep one.
**Fix:** Delete G40; add cross-reference in G14: "(See also §11 Lessons G40 — same rule.)" Mark G40 as "RESERVED (duplicate of G14)".

---

### F9 — MEDIUM — G25 and G40/G14 overlap on "verified" claim
**Rule:** G25 — "Claim 'verified' only for things executed this run."
**Problem:** Overlaps with G14/G40. G25 adds "this run" temporal scope which is useful; G14/G40 add "real trigger environment" which is also needed. Merge into one rule with both dimensions.
**Fix:** In G14 replacement (see F8), combine: "Claim 'verified' only for things executed this run under the real trigger environment (systemd-run for revival, not interactive shell)." Delete G25, mark RESERVED.

---

### F10 — MEDIUM — G12 and G33 both prohibit polling (duplicate)
**Rule:** G12 — "No polling; native completion wakes parent." G33 — "No polling loops, no broadcast questions, no webhook child-completions."
**Problem:** Duplicate prohibition. G33 is more comprehensive (also covers broadcast questions, webhook child-completions).
**Fix:** Delete "No polling; native completion wakes parent" from G12; keep G33 as the canonical polling rule. Add cross-reference in G12: "(Polling prohibited per G33.)"

---

### F11 — MEDIUM — G6 "Metrics are hypotheses, not goals" is unfalsifiable
**Rule:** G6 — "Metrics are hypotheses, not goals. Improving a metric is not success unless the metric has been validated (Rule G7)."
**Problem:** No testable criterion. It's a philosophical stance, not an enforceable rule. G7 already requires validation; G6 adds no operational constraint.
**Fix:** Replace G6 with an operational gate:
> **Rule G6 — Metric improvement without validation is not progress.**  
> A run may not claim progress on a metric whose STATE.md row has `status: proposed` or `unmeasured`. Progress claims require `status: validated` (per G7) or at minimum `defined` with a recorded baseline measurement from this run.

---

### F12 — MEDIUM — G7 "Validation requires independent evidence" lacks criteria
**Rule:** G7 — Three bullets: critic challenged, verifier tested, orchestrator recorded evidence.
**Problem:** "Independent evidence" is undefined. No mechanism to verify independence. No required artifact format.
**Fix:** Replace G7 with:
> **Rule G7 — Validation gate: critic + verifier + recorded evidence.**  
> A metric graduates from `proposed` → `validated` only when STATE.md `lessons` (or a linked validation log) contains: (1) a critic's written challenge to the metric→goal link, (2) a verifier's test of that link against ≥2 independent examples/outcomes not used in metric design, (3) the orchestrator's signed acceptance. All three must reference distinct runs or agents. Without all three, status remains `proposed`.

---

### F13 — MEDIUM — G8 "Metric gaming detection mandatory" has no enforcement
**Rule:** G8 — "Every metric definition must include... How it could be gamed... Countermeasures or independent checks."
**Problem:** No check that this analysis exists when a metric is added. No periodic re-review.
**Fix:** Add to G8: "This analysis is required at metric creation (METRICS.md row addition) and at each validation (G7). The run adding a metric must append the gaming analysis to STATE.md `lessons` with tag `gaming-analysis:<metric_id>`."

---

### F14 — MEDIUM — G17 "Add one new candidate metric per run if a better signal exists" is subjective
**Rule:** G17 — "Add one new candidate metric per run if a better signal exists."
**Problem:** "If a better signal exists" is a judgment call with no trigger. Runs can always claim no better signal exists.
**Fix:** Replace G17 with:
> **Rule G17 — Metric gap review every run; propose if coverage < 1.0.**  
> Each run computes O6 `metric_coverage` (processes with metric+automated-collector / total processes from METRICS.md). If O6 < 1.0, the run must propose at least one new candidate metric for an unmeasured process, with source, target, and gaming analysis (G8), added to METRICS.md as `status: proposed`.

---

### F15 — MEDIUM — G21 "Update STATE.md at 85% budget" but no enforcement of "before any long operation"
**Rule:** G21 — "Update STATE.md before any long operation and at 85% budget."
**Problem:** "Long operation" undefined. No threshold. BRIEF.md step 8 only has the 85% trigger.
**Fix:** Replace G21 with:
> **Rule G21 — Externalize STATE.md at 85% budget and before any operation estimated >10 min.**  
> Update: `working_on`, `next` (re-prioritized from BACKLOG.md), `lessons`, `blockers`, metrics table, and run-log line: `<timestamp> began: <summary>` / `<timestamp> ended: <outcome> ; metrics: <3 key numbers>`. At 85% of wall-clock budget, stop all work and perform this update regardless of unfinished tasks.

---

### F16 — MEDIUM — G31 "Never infer death from lastUpdate age" but no positive liveness check required
**Rule:** G31 — "Never infer death from `lastUpdate` age. Prefer recorded runner PID; check `status` on attention notices."
**Problem:** No rule mandating the positive check (PID, attention notice). Only says what not to do.
**Fix:** Replace G31 with:
> **Rule G31 — Liveness via PID and attention notices, not timestamps.**  
> To determine child/worker status: (1) read recorded runner PID from launch record; (2) check process existence and CPU/io; (3) check for pending supervisor `input_required` notices. Never use `lastUpdate` age alone. If PID dead and no completion artifact → treat as failed. If PID alive but zero CPU/io >10 min → investigate per G42.

---

### F17 — LOW — G13 "Provider failure = do it directly, record in blockers" but no timeout on "stall waiting"
**Rule:** G13 — "If a nim-* spawn fails because its provider has no key in the environment, the parent does the work directly and records the failure in STATE.md `blockers`. Never stall waiting."
**Problem:** "Never stall waiting" is good but no max wait before declaring provider failure. BRIEF.md says "fast-fail (<90 s)".
**Fix:** Add to G13: "Provider spawn failure must be detected within 90 s (per BRIEF.md models.conf chain fast-fail)."

---

### F18 — LOW — G15 "Stop launching subagents at 70% budget" but no rule for the 30% reserve breakdown
**Rule:** G15 — "Reserve the final 30% for measurement, liveness duty, externalization, and commit."
**Problem:** BRIEF.md says same. But GOVERNANCE has no rule that the 30% reserve is enforced (e.g., hard stop on new subagents at 70%).
**Fix:** Add to G15: "Enforced by the run: at 70% of wall-clock budget, the parent must not launch new nim-* children; any in-flight children continue."

---

### F19 — LOW — G19 "Never stop or disable sc-revive.timer" but no mention of cron self-heal
**Rule:** G19 — "The timer is the heartbeat. The agent only maintains it."
**Problem:** README.md and BRIEF.md describe dual timer+cron with mutual self-heal. G19 only protects the timer.
**Fix:** Replace G19 with:
> **Rule G19 — Never stop or disable `sc-revive.timer` or its crontab line; both self-heal each other.**  
> The timer and the cron entry are co-primary heartbeats. The agent maintains both. `install.sh` restores both; `status.sh` checks both. Disabling either is a `blocker` requiring immediate repair.

---

### F20 — LOW — G46 "GOVERNANCE.md changes require operator approval OR autonomous decision with evidence" — weak guard
**Rule:** G46 — "An autonomous run may propose a change by appending to STATE.md `lessons` with the proposed diff and rationale. The operator ratifies or overrules in the next interaction."
**Problem:** An autonomous run could write a weak "evidence" entry and change governance without real operator review. No requirement for the operator to explicitly approve before the change takes effect in the run.
**Fix:** Replace G46 with:
> **Rule G46 — GOVERNANCE.md changes require explicit operator approval before taking effect.**  
> An autonomous run may propose a change by appending to STATE.md `lessons` with the proposed diff, rationale, and evidence. The change does NOT take effect in that run. The operator must explicitly approve (by editing GOVERNANCE.md or recording approval in STATE.md) before the next run applies it. Unapproved proposals are inert.

---

---

## Rules Deliberately Left Alone (no change)

| Rule | Reason |
|---|---|
| G1–G3 | Aligned with AGENTS.md goal intake doctrine; no contradiction found. |
| G5 | Source+target requirement is measurable and enforced by METRICS.md schema. |
| G9 | Retire misleading metrics — operational, has STATE.md retirement mechanism. |
| G11 | Recovery first — matches BRIEF.md step 2 exactly. |
| G16 | Recompute every metric from real data — enforced by metrics.py --format state. |
| G18 | Run status.sh — matches BRIEF.md step 7 exactly. |
| G20 | Edits to revive/* validation — matches BRIEF.md step 7 (bash -n, systemd-analyze). |
| G22 | Bad news plainly in blockers — matches BRIEF.md step 8. |
| G23 | Git commit format — matches BRIEF.md step 9. |
| G24 | No commit = no progress — matches BRIEF.md step 9. |
| G26 | Evidence over vibes — philosophical but backed by G7/G25/G26 cross-references. |
| G27–G30 | COMMS-PROTOCOL.md rules — faithfully transcribed, no contradictions. |
| G32 | Idempotency — matches COMMS-PROTOCOL.md. |
| G34–G36 | Persistence doctrine — match AGENTS.md §Persistence and recovery. |
| G38–G43 | Lessons from STATE.md — evidence-backed, operational. |
| G44–G45 | Skill packaging gate — measurable (7 HEALTHY runs, 3 progress runs). |
| G47 | Governance change logging — operational, no issue. |

---

## 5 Most Important Changes

1. **G10 rewritten (F1+F2)** — fixes the critical contradiction with "never idle" doctrine and corrects the work source from STATE.md to BACKLOG.md.
2. **G48 added (F3)** — enforces metrics-first gate: no code before metric defined in METRICS.md.
3. **G49 added (F4)** — implements research swarm trigger at <3 backlog items, per AGENTS.md/BRIEF.md.
4. **G50 added (F5)** — mandates git worktree lanes and "never edit main while lane open."
5. **G46 hardened (F20)** — requires explicit operator approval before governance changes take effect, preventing autonomous drift.

---

## Edited GOVERNANCE.md Verification

After applying all edits above, the edited GOVERNANCE.md was re-read end-to-end. No internal contradictions remain. All rules now align with AGENTS.md, COMMS-PROTOCOL.md, BRIEF.md, BACKLOG.md, METRICS.md, README.md, and STATE.md. Numbering kept stable where possible; new rules appended in clearly marked §14 "Missing Doctrine Rules (Added by Review)" and duplicates marked RESERVED with cross-references.
