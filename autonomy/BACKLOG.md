# BACKLOG — the single ordered list of ideas to implement (never let it run dry)

Read this first in every invocation. Pick the top item that is `open`, not `in-flight`, fits the budget, and
has the highest expected metric movement; implement it (in a work-tree lane if it writes files); measure; commit;
update this file. Fewer than 3 open implementable items → run a research swarm (B10 protocol) to refill it.
Sizes: S ≤ 1 run · M ≤ 1 day · L multi-day (break down further before starting). Format:
`- [ ] [ID] size Title — what · done when: … · moves: METRICS ids · status: open|in-flight(<lane>)|blocked(<why>)`

## Now (this wave — in flight)
- [ ] [B51] S Aggregate experiment credit circuit breaker — include research + runtime requests/tokens in one budget, block new launches at cap, preserve artifacts, and require timeout usage inspection before retry · done when: the 43-request/912,398-token incident is reproduced as a fixture and a cap prevents the next launch · moves: I6, O10, I2 · status: open (required before further model-backed tooling rounds)
- [ ] [B46] S Automate O12 validated-lane merge queue — parse BACKLOG gate evidence, lane ancestry/cleanliness, and first main merge · done when: fixtures and the live accepted-lane count reproduce from one collector · moves: O12, O6 · status: open
- [ ] [B45] M Strategic autonomy → semantic-coercion timeline — dated priorities, metric gates, product milestones, and the continuous-improvement loop · done when: canonical document passes lane gate, global ROADMAP links it, and repository-scoped agents receive it without contacting outside peers · moves: O1, O7, O13 · status: in-flight(lane/strategic-timeline; HEAD 51748dd; independent review addressed + final gate PASS; global AGENTS/ROADMAP scoped; 14 out-of-repository deliveries recorded as operator-corrected scope violation, no further contact; awaiting interactive merge)
- [ ] [B47] S Daily morning self-improvement ritual — 09:00 local native repository-scoped council, 30-min target/3h cap, I1–I5 metrics, immediate experiment execution without displacing roadmap · done when: task list + first bake-off plan are gated and the ritual appears in the strategic timeline · moves: I1, I2, I3, I4, I5 · status: in-flight(lane/strategic-timeline; commit 51748dd; 152-line task list + required markers + final gate PASS; starts 2026-11-30 09:00 local; awaiting interactive merge)
- [ ] [B48] M First improvement project: sub-agent package bake-off — incumbent vs tintinweb/pi-subagents, 1aboveio/pi-better-harness, amosblomqvist/pi-interactive-subagents, HamdiMaz/pi-sub-agent; isolated matched fixtures, round-1 imbalance screen, round-2 real roadmap tasks · done when: measured promote/reject/inconclusive decision with independent review and rollback · moves: R-task_implementation, O10, I4, I5 · status: in-flight(lane/tooling-bakeoff; commit 5fed058 + gate PASS; better-harness 1563 PASS/7 skip advanced to isolated canary, Hamdi 62 PASS fallback, incumbent unchanged; matched runtime INCONCLUSIVE after measured research credit-cap breach)
- [ ] [B40] S Deterministic package drift checks — package_skill.sh timestamp substitution and precise placeholder detection · done when: two generations plus --check are deterministic and validation-stack gate passes · moves: O3, O2 · status: in-flight(lane/validation-stack; gate PASS 2026-11-28T19:12Z; merge refused inside hourly run)
- [ ] [B39] S Context-guard TUI banner — pi extension (~/.pi/agent/extensions/context-guard.ts): on assistant turn end read
      message.usage.totalTokens; ≥75% of CONTEXT_LIMIT (400K) → visible WARN banner each turn, ≥100% → HARD banner + one-line
      instruction to write the handoff and end · done when: banner shows in a real session at ≥300K · moves: O3, O8
- [ ] [B38] S Live-config invariance — status: in-flight(lane/validation-stack; relocation tests + full gate PASS 2026-11-28T19:12Z; merge refused inside hourly run) · incident 2026-11-28 10:00–11:13 EST: a relocation test/install run from inside a lane
      overwrote live units, cron, gate and manifest with lane paths; the 11:00 run executed the lane's runner; the 10:00 run
      edited its own runner mid-execution (exit 2, no ledger). Add: install.sh refuses to run from a worktree whose path is
      not the main checkout unless --dry-run/NO_SYSTEMD; tests md5-compare ~/.config/sc-revive/*, the two units and
      `crontab -l` before/after; BRIEF: never edit autonomy/revive/* from inside a run · moves: L1, L3, O3
- [x] [B18] S Stale metrics tests + gate baseline — 3 tests in autonomy/tests/test_metrics.py fail on main after
      7c1831a (detail text, 0.67 vs unmeasured, table line count); align tests to current semantics or retire the
      legacy-MDD metric (supervisor stopped 2026-11-28); make lane.sh gate fail only on NEW failures vs main ·
      done when: pytest green on main and a lane that changes no tests cannot fail on pre-existing ones · moves: O3, O6 · done 2026-11-28T14:05Z
- [x] [B19] S BRIEF lane etiquette — never write in a lane a live child owns; main commits limited to ledger files;
      use lane.sh new/gate/merge · done 2026-11-28T08:30Z
- [x] [B20] S lane.sh clean path bug — lanes live in <parent>/sc-lanes/<id> (one convention) · done 2026-11-28T08:30Z
- [x] [B2a] S Metrics framework: registry+loader+2 collectors+tests — registry.yaml + registry.py loader + L3 gap_max_24h + L4 budget_utilization collectors + 25 unit tests · done when: pytest green on main, all 4 new metrics compute from real data · moves: O6, L3, L4, P3 · done 2026-11-28T14:20Z (merged 4 commits)
- [ ] [B2b] M Metrics framework: remaining collectors — implement collectors for P1, P2, P3, O1-O8, R-* metrics from METRICS.md · done when: every 'defined' metric has a working collector · moves: O6, L3, L4, P3 · status: in-flight(lane/b2b-gated-latency; O11 collector + 67 tests gate PASS 2026-11-28T20:24Z; awaiting interactive merge)
- [x] [B2c] S Metrics framework: history/trend — metrics_history.jsonl snapshots + compute_trends/format_trends (Δ24h, Δ7d) + 9 tests · done when: history appended per run, trends computable · moves: O6, L3, L4, P3 · done 2026-11-28T14:40Z (metrics.py part; status.sh integration pending B17 skill-packaging)
- [ ] [B3] S Lane helper — `autonomy/lane.sh new|status|merge|clean` wrapping git worktrees with a validator
      gate before merge · done when: create → commit in lane → merge (gate passes/fails correctly) → clean, with
      tests · moves: O3, O2 · status: done — merged 9d77bfe, 19 checks — GATE PASSED, ready for parent merge
- [ ] [B4] M Roster + tools matrix — `ROSTER.md` (process → role → existing nim-* coverage → gaps → proposed
      agents with model-by-evidence) and `TOOLS.md` (per role: tools, skills, docs, env) · done when: every
      process has ≥1 role, every role has its tools/skills named, every gap has an owner · moves: O6 ·
      status: done — merged; ROSTER.md (5 full/3 partial/2 none) + TOOLS.md (10 gaps) — COMMITTED, ready for parent merge
- [ ] [B5] M Legacy MDD audit — `docs/MDD-LEGACY-AUDIT.md`: reusable assets in ~/projects/mdd (task queue,
      reconcile, cycle semantics, specs), what broke and why, migration plan into this kit · done when: each
      asset marked keep/port/drop with evidence · moves: O3 · status: DONE 2026-11-28T20:29Z — 20/20 assets have verdict + line evidence (4 keep/7 port/9 drop); legacy 15/15 unittest PASS; B8 audit dependency satisfied
- [ ] [B6] S GOVERNANCE.md review — 47 rules written by an unattended run: contradictions with AGENTS.md,
      unmeasurable rules, missing doctrine (never-idle, metrics-first, research swarm, work-tree lanes) ·
      done when: exact edits proposed as a patch · moves: O4, O5 · status: blocked(proposed — autonomy/docs/GOVERNANCE.proposed.patch; operator approval required per G46; strip trailing whitespace to pass gate) — COMMITTED, ready for parent merge
- [ ] [B7] M Integrate B2–B6 — validator gate, merge to main, re-run install.sh (tag), update STATE/BACKLOG ·
      done when: main is green, tag moved, status HEALTHY · moves: O1, O3 · status: open — B2a/B2c/B17 done; B3/B4/B5 merged; B6 pending operator approval per G46; next: B2b, B6 merge

- [ ] [B49] S Communication tooling selection — compare native supervisor, scoped remote-pi mesh, MCP, and WAN/A2A boundaries using delivery semantics, recovery, integration fit, and credit cost · done when: scorecard selects a default per seam with measured fixtures and rollback · moves: O10, O13, I2 · status: in-flight(lane/tooling-bakeoff; commit 5fed058 + gate PASS; hybrid native supervisor/canary callbacks + scoped remote-pi + MCP + Mattermost selected per seam; A2A deferred; no global config change)
- [ ] [B50] M Evidence database + reusable tool registry — refine candidate/evaluation SQLite storage and register selected swarm/communication/evaluation tools with provenance, scopes, costs, and rollback · done when: schema migrations, fixture queries, and one real SC-1 evidence import/query reproduce · moves: O2, O7, O10 · status: in-flight(lane/evidence-tooling; commit d1c675d; 7/7 focused tests + real 15-candidate/46-run/7-tool import-query PASS; full gate FAIL only on legacy MDD test reproduced on main; awaiting baseline fix + interactive merge)

## Next
- [ ] [B8] M Task-queue model — port the legacy MDD task queue into this kit: backlog items become tasks with
      acceptance criteria + target metric delta; reconcile orphans; progress enforcement already exists ·
      done when: BRIEF step "pick one objective" reads the queue; stale leases recovered after a crash · moves: O1 ·
      status: in-flight(lane/validation-stack; 78 pytest + all shell tests + gate PASS 2026-11-28T19:12Z; merge refused inside hourly run)
- [ ] [B9] S Never-idle loop — REOPENED 2026-11-28: measured 8/9 unattended runs used <30% of budget (median 6.5 min); BRIEF step 11
      is now an explicit work loop with a 70% budget floor; done when L4 ≥0.7 on 3 consecutive unattended runs · originally landed in BRIEF.md step 11 + ~/.pi/agent/AGENTS.md doctrine (2026-11-28T08:40Z);
      done when L4 shows ≥3 consecutive runs with budget_utilization ≥ 0.3 (collector pending, B2) · moves: L4
- [ ] [B10] M Research swarm protocol — `research/SWARM.md` + workflow template: 5 lenses (internal evidence,
      OSS/competitor landscape, academic, failure/risk, cost/effort) → BACKLOG entries with evidence and a
      "thread to pull" verdict · done when: one swarm run produces ≥3 accepted items (O7 measurable) · moves: O7 ·
      status: in-flight(interactive session 2026-11-28)
- [x] [B12] S Daily digest — autonomy/digest.sh + BRIEF step 12 (≤1 post/23h via the hourly run) ·
      done · moves: O9
- [ ] [B13] M Rate governor (ROADMAP R14; + R-C5, R-C9, R-F7) — measure the real NIM free-tier ceiling, then fleet-wide cap + per-model
      concurrent-children budget, 429 → 60 s pause; needed as lanes scale (8 children ran today) ·
      done when: a 30-request burst trips nothing · moves: R-cost
- [ ] [B16] S Semantic-coercion research triage — research tree committed; docs/SEMANTIC-COERCION-PLAN.md inventories 15 candidates, 12 scenarios, 54 v0 runs and sequences SC-1–SC-4 · done when: tree clean, plan in docs/ · moves: O2 · status: in-flight(lane/b16-research-triage; 17/17 plan references exist + docs gate PASS 2026-11-28T20:41Z; awaiting interactive merge)
- [x] [B17] M Skill packaging v2 — autonomy/skill/ is a FORK of revive/ (install.sh + BRIEF.md drifted within 3h;
      its 04:05 relocation test wrote a non-JSON line into the live ledger, i.e. it shared the live state dir).
      Make it GENERATED: `autonomy/package_skill.sh` renders skill/ from revive/* + templates and fails if skill/
      differs from the rendered output; relocation test runs with SC_REVIVE_STATE=$(mktemp -d) and an isolated
      session dir, never the live ledger/lock; SKILL.md validated against the pi skills doc format · done when:
      identity test + isolated relocation test pass in CI · moves: O3, O2 · status: DONE 2026-11-28T15:10Z — B17a generated skill/ with drift guard; B17b implemented in revive/ (boot.sh KIT_REL, install.sh --dry-run + isolated smoke + kit_rel manifest + STOP check), skill/ regenerated, relocation tests passed (dry-run, isolated smoke, fresh repo no-commit + one-commit installs); package_skill.sh --check passes.

- [x] [B21] S Auth expiry guard — auth.json OAuth token expires 2026-12-06 (R-F5): status.sh + metrics report days-to-expiry
      per provider; alert at ≤7 days; models.conf order reflects it; calendar item to re-auth before Dec 6 · moves: L1, L2 · status: DONE 2026-11-28T15:30Z — L5 auth_expiry_days metric added to metrics.py (reads auth.json expiry field), registry.yaml (status=automated), STATE.md table; 62 tests pass; min days to expiry: 9.4 across 1 provider
- [ ] [B22] M Split the hourly run by task weight (R-C1 + R-F10) — the fixed ledger/liveness work (BRIEF 1–3, 7–9, 12) runs on a
      cheap model; implementation runs on the strong one; or a separate 10-min "liveness tick" hourly + work runs less often ·
      done when: O10 per run drops ≥50% with L1–L4 unchanged · moves: O10, L4, O9
- [ ] [B23] S Child deadlines + retry budget (R-C6, R-F6, R-A10) — per-child piRetry max delay ≤5 min, every brief carries a
      time-box and "commit what passes", parent stall check at 10 min (zero output + idle → steer, then stop) · moves: O5, L4 ·
      status: in-flight(lane/child-deadlines; child 445163c completed; 26 contract checks + 62 pytest + lane tests PASS;
      full gate FAIL only on reproduced main package drift/`@@` placeholder owned by B40; awaiting baseline fix + interactive merge)
- [ ] [B24] S Per-run telemetry → O10 (R-C7, R-C2) — aggregate requests/tokens from session files per run and per lane into
      metrics_history; smoke runs excluded · done when: O10 is `automated` and measured · moves: O10, O6 ·
      status: in-flight(lane/run-telemetry; commit 117053f recovered from failed child b0ffa5f7; 69 focused tests + 94-test gate PASS;
      real O10=25.02 requests/commit over 15 measured runs at 2026-11-28T22:15Z; awaiting interactive merge)
- [ ] [B42] S Explicit operator-correction events → O9 — add a structured correction-event source distinct from STOP-path tests,
      then automate corrections/day without inferring intent from process exits · done when: real and test STOP fixtures remain excluded,
      explicit corrections produce a measured rate · moves: O9, O6 · status: in-flight(lane/operator-corrections; commit a840039, 71 tests + full gate PASS 2026-11-28T23:30Z; real O9=0.0 since source initialization; awaiting interactive merge)
- [ ] [B43] S Automate L6 ledger finalization rate — parse compact hourly began/ended IDs, expose the collector, registry, and STATE-table output,
      and cover unmatched, duplicate, legacy, and empty-log fixtures · done when: collector tests pass and live L6 is computed from STATE.md ·
      moves: L6, O6, L4 · status: in-flight(lane/ledger-finalization; commit b3c14d4, 68 tests + full gate PASS 2026-11-28T23:12Z; live L6 collector executed; awaiting interactive merge)
- [ ] [B41] S L4 latest-run ordering — compute_budget_utilization sorts by timestamp but reads the unsorted list,
      so ledger order can make `latest` stale · done when: oldest-first and timestamp-tie fixtures pass and live L4 latest
      matches the newest non-smoke run · moves: L4, O6 · status: in-flight(lane/budget-latest-ordering; commit 701f7ef,
      64 pytest + full gate PASS 2026-11-28T21:35Z; live lane latest=1.0 vs stale main=0.149; awaiting interactive merge)
- [ ] [B25] S Both schedulers lost (R-F1) — AGENTS.md already requires a session-start status check/repair; document the operator-opt-in root-timer recovery option without running the agent as root · done when: the option and its security boundary are documented and docs checks pass · moves: L1, L3 · status: in-flight(lane/session-start-liveness-doc; commit 8536616; documentation gate PASS 2026-11-29T00:40Z; root-timer design explicitly untested; awaiting interactive merge)
- [ ] [B26] S STOP check in boot.sh too (R-F8) — operator stop must precede the integrity gate; implementation already exists (1bd0b37), add an isolated regression proving STOP exits 0 before manifest/kit repair and never executes the runner · done when: the regression and lane gate pass · moves: O9 · status: in-flight(lane/boot-stop-regression; commit fd23950; 6/6 regression assertions + lane shell syntax PASS; full gate FAIL only on reproduced main package drift owned by B40; awaiting baseline fix + interactive merge)
- [ ] [B44] S Structured orchestrator-conflict events → O13 — log ownership notice, peer handoff, and preserved lane IDs; automate conflict-resolution rate · done when: the 20261128T190000 conflict and one fixture produce a measured O13 without inferring ACK from silence · moves: O13, O9 · status: open (real 20261128T190000 conflict manually measured 1/1; structured events, fixture, and collector pending)
- [ ] [B29] S Failure-reflection cards (R-A3) — each validator failure becomes a compact card (symptom → cause → fix) in STATE lessons;
      cards are re-read by the next lane on the same item · moves: O3, O5
- [ ] [B30] S Counter-metric column (R-A1) — every optimized metric in METRICS.md gets an independent outcome check; stop optimizing
      when they diverge (L4 vs P2, O4 vs O3, coverage vs rework) · moves: O6, O3
- [x] [B31] S Smoke on a cheap model (R-C8) — SC_REVIVE_SMOKE uses a dedicated small-model line in models.conf, never the 550B · moves: O9, O10 · status: DONE 2026-11-28T15:38Z — models.conf adds nemotron-3-nano smoke probe line; sc-revive.sh uses it exclusively when SC_REVIVE_SMOKE=1; skill/ regenerated and byte-identical

- [ ] [B32] S Evidence-based routing for implementation lanes (R-I3) — all 3 timed-out coders + the stalled critic ran Mistral
      Large 4 (nim-coder/nim-critic); run one bounded 10-min implementation fixture on nim-coder (Mistral) vs nim-coder with
      model override step-5-preview and nemotron-3-ultra; measure R-task_implementation + elapsed; reassign nim-coder's model
      on evidence · moves: R-task_implementation, O5, O3
- [ ] [B33] M Lane leases (R-I2) — in-flight(lane/validation-stack): full gate PASS 2026-11-28T19:12Z; merge refused inside hourly run · — lane.sh new writes .lease (owner run id, ts); pre-commit hook in the lane refuses commits from
      non-owner sessions while the lease is fresh; merge refuses while leased · done when: a non-owner commit in a leased lane
      fails without changing HEAD · moves: O3, O8
- [ ] [B34] S Baseline-aware gate (R-I6) — in-flight(lane/validation-stack): inherited-failure fixture + full gate PASS 2026-11-28T19:12Z; merge refused inside hourly run · — lane.sh gate runs tests on main and on the lane; fails only on NEW failures · moves: O3
- [x] [B35] S Substantive progress + commit discipline (R-I4) — DONE 2026-11-28T16:25Z: P2s=0.73, P3 live (median 2 files; 15% >400 lines) — P2 counts only commits touching non-ledger files; P3 collector
      flags >400-line and >50-file commits; BRIEF bans `git add -A` (done) · moves: P2, P3, O3
- [ ] [B37] S Review reproduction rule (R-I10) — a CRITICAL/HIGH finding must include the command that reproduces it; un-reproduced
      findings are 'hypothesis'; feeds O4 true-positive accounting · moves: O4 · status: in-flight(lane/b37-review-reproduction; docs protocol gate PASS 2026-11-28T20:25Z; awaiting interactive merge)

## Later
- [ ] [B14] S Backlog retrospective — every 10 runs: O7, O1, retire stale items, record lessons · moves: O1
- [ ] [B15] M Context-continuity decision — docs/context-compaction-review.md (30 KB) exists; decide fresh
      session vs continued session per run, with evidence · done when: decision recorded in BRIEF + STATE · moves: O10
- [ ] [B11] L Skill packaging — SKILL.md for the whole kit; relocation test in a fresh directory; fresh-machine
      install in ≤5 commands · done when: install succeeds from a copy outside this repo · moves: O2

## Done
- [x] [B1] M Hourly revival kit v1 — timer + cron, boot gate, STOP, ledger, alerts; proven over 3 unattended
      hours (01:00, 02:00, 03:00 EST 2026-11-28) · moves: L1, L2
- [x] [B0] S Liveness metrics.py (7 metrics) + 28 unit tests — landed by unattended runs 16d3b09, f54e565
