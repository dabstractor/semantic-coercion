# BACKLOG — the single ordered list of ideas to implement (never let it run dry)

Read this first in every invocation. Pick the top item that is `open`, not `in-flight`, fits the budget, and
has the highest expected metric movement; implement it (in a work-tree lane if it writes files); measure; commit;
update this file. Fewer than 3 open implementable items → run a research swarm (B10 protocol) to refill it.
Sizes: S ≤ 1 run · M ≤ 1 day · L multi-day (break down further before starting). Format:
`- [ ] [ID] size Title — what · done when: … · moves: METRICS ids · status: open|in-flight(<lane>)|blocked(<why>)`

## Now (this wave — in flight)
- [x] [B18] S Stale metrics tests + gate baseline — 3 tests in autonomy/tests/test_metrics.py fail on main after
      7c1831a (detail text, 0.67 vs unmeasured, table line count); align tests to current semantics or retire the
      legacy-MDD metric (supervisor stopped 2026-11-28); make lane.sh gate fail only on NEW failures vs main ·
      done when: pytest green on main and a lane that changes no tests cannot fail on pre-existing ones · moves: O3, O6 · done 2026-11-28T14:05Z
- [x] [B19] S BRIEF lane etiquette — never write in a lane a live child owns; main commits limited to ledger files;
      use lane.sh new/gate/merge · done 2026-11-28T08:30Z
- [x] [B20] S lane.sh clean path bug — lanes live in <parent>/sc-lanes/<id> (one convention) · done 2026-11-28T08:30Z
- [x] [B2a] S Metrics framework: registry+loader+2 collectors+tests — registry.yaml + registry.py loader + L3 gap_max_24h + L4 budget_utilization collectors + 25 unit tests · done when: pytest green on main, all 4 new metrics compute from real data · moves: O6, L3, L4, P3 · done 2026-11-28T14:20Z (merged 4 commits)
- [ ] [B2b] M Metrics framework: remaining collectors — implement collectors for P1, P2, P3, O1-O8, R-* metrics from METRICS.md · done when: every 'defined' metric has a working collector · moves: O6, L3, L4, P3 · status: open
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
      asset marked keep/port/drop with evidence · moves: O3 · status: done — autonomy/docs/MDD-LEGACY-AUDIT.md (4 keep/7 port/9 drop) — NO WORK YET
- [ ] [B6] S GOVERNANCE.md review — 47 rules written by an unattended run: contradictions with AGENTS.md,
      unmeasurable rules, missing doctrine (never-idle, metrics-first, research swarm, work-tree lanes) ·
      done when: exact edits proposed as a patch · moves: O4, O5 · status: blocked(proposed — autonomy/docs/GOVERNANCE.proposed.patch; operator approval required per G46; strip trailing whitespace to pass gate) — COMMITTED, ready for parent merge
- [ ] [B7] M Integrate B2–B6 — validator gate, merge to main, re-run install.sh (tag), update STATE/BACKLOG ·
      done when: main is green, tag moved, status HEALTHY · moves: O1, O3 · status: open (wave-1 integrated except B2/B6; next: B2a, B17, B18) — originally: blocked(parent integrates after
      lanes B2–B6 land and pass review; do NOT merge partial lanes from an hourly run)

## Next
- [ ] [B8] M Task-queue model — port the legacy MDD task queue into this kit: backlog items become tasks with
      acceptance criteria + target metric delta; reconcile orphans; progress enforcement already exists ·
      done when: BRIEF step "pick one objective" reads the queue; stale leases recovered after a crash · moves: O1 ·
      status: blocked(until lane/mdd-audit lands its detailed queue design — do not start from the legacy code)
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
- [ ] [B16] S Semantic-coercion research triage — 26 untracked research files from 2026-11-25: commit as WIP,
      write the P2 plan (what exists, what the PRD asks next) · done when: tree clean, plan in docs/ · moves: O2
- [ ] [B17] M Skill packaging v2 — autonomy/skill/ is a FORK of revive/ (install.sh + BRIEF.md drifted within 3h;
      its 04:05 relocation test wrote a non-JSON line into the live ledger, i.e. it shared the live state dir).
      Make it GENERATED: `autonomy/package_skill.sh` renders skill/ from revive/* + templates and fails if skill/
      differs from the rendered output; relocation test runs with SC_REVIVE_STATE=$(mktemp -d) and an isolated
      session dir, never the live ledger/lock; SKILL.md validated against the pi skills doc format · done when:
      identity test + isolated relocation test pass in CI · moves: O3, O2 · status: B17a DONE (generated skill/, --check drift guard, test; nim-coder/Step 5) — B17b remains: install.sh --dry-run, isolated relocation test, kit_rel_path manifest, STOP in boot.sh (B26); touches autonomy/revive/* so the PARENT applies it with install.sh, not via the lane gate. DESIGN FIX required: (a) skill/STATE.md must come from a template (revive/STATE.template.md), never the live ledger; (b) `package_skill.sh --check` must run in lane.sh gate for lanes that change revive/*, metrics.py, GOVERNANCE.md or BRIEF.md, with regeneration in-lane (observed 2026-11-28 09:35: --check failed on main right after merge because sources had moved)
      Review 2026-11-28 (14 findings, 3 blockers) fixes the spec: implement in revive/ FIRST, then generate skill/.
      (1) install.sh: accept SC_REVIVE_STATE / SC_REVIVE_STOP_FILE / SC_REVIVE_WORK_REPO / --dry-run (no systemd,
      cron, manifest); smoke test uses a throwaway STATE_DIR; cron install goes through --cron-line with a dry-run.
      (2) tag/manifest: gate the tag move on `git rev-parse -q --verify HEAD`; if no commits, write manifest
      `uninitialized` and have boot.sh skip integrity until the first commit+install (never an empty-hash manifest).
      (3) manifest carries kit_rel_path; boot.sh verifies `revive-stable:<kit_rel_path>/<file>` — no hardcoded
      autonomy/revive/. (4) boot.sh/cron line/units: one placeholder set (@@REPO@@, @@KIT_REL@@, @@CFG@@), %h only in
      units, $HOME elsewhere. (5) SKILL.md frontmatter per docs/skills.md (allowed-tools syntax, description ≤1024);
      body repo-agnostic; BRIEF.md/GOVERNANCE.md/STATE.md templated from source, never hand-edited copies.
      (6) Relocation test: tmp dir + git init + no commits, dry-run install, then one commit + install, gate
      verifies; all with isolated state. (7) package_skill.sh renders skill/ and the test asserts byte identity.

- [ ] [B21] S Auth expiry guard — auth.json OAuth token expires 2026-12-06 (R-F5): status.sh + metrics report days-to-expiry
      per provider; alert at ≤7 days; models.conf order reflects it; calendar item to re-auth before Dec 6 · moves: L1, L2
- [ ] [B22] M Split the hourly run by task weight (R-C1 + R-F10) — the fixed ledger/liveness work (BRIEF 1–3, 7–9, 12) runs on a
      cheap model; implementation runs on the strong one; or a separate 10-min "liveness tick" hourly + work runs less often ·
      done when: O10 per run drops ≥50% with L1–L4 unchanged · moves: O10, L4, O9
- [ ] [B23] S Child deadlines + retry budget (R-C6, R-F6, R-A10) — per-child piRetry max delay ≤5 min, every brief carries a
      time-box and "commit what passes", parent stall check at 10 min (zero output + idle → steer, then stop) · moves: O5, L4
- [ ] [B24] S Per-run telemetry → O9/O10 (R-C7, R-C2) — aggregate requests/tokens from session files per run and per lane into
      metrics_history; smoke runs excluded · done when: O9 and O10 are `automated` · moves: O9, O10, O6
- [ ] [B25] S Both schedulers lost (R-F1) — add to ~/.pi/agent/AGENTS.md: any session start runs autonomy/revive/status.sh when the
      kit exists and repairs if unhealthy; document the root-timer option · moves: L1, L3
- [ ] [B26] S STOP check in boot.sh too (R-F8) — operator stop must precede the integrity gate · moves: O9
- [ ] [B29] S Failure-reflection cards (R-A3) — each validator failure becomes a compact card (symptom → cause → fix) in STATE lessons;
      cards are re-read by the next lane on the same item · moves: O3, O5
- [ ] [B30] S Counter-metric column (R-A1) — every optimized metric in METRICS.md gets an independent outcome check; stop optimizing
      when they diverge (L4 vs P2, O4 vs O3, coverage vs rework) · moves: O6, O3
- [ ] [B31] S Smoke on a cheap model (R-C8) — SC_REVIVE_SMOKE uses a dedicated small-model line in models.conf, never the 550B · moves: O9, O10

- [ ] [B32] S Evidence-based routing for implementation lanes (R-I3) — all 3 timed-out coders + the stalled critic ran Mistral
      Large 4 (nim-coder/nim-critic); run one bounded 10-min implementation fixture on nim-coder (Mistral) vs nim-coder with
      model override step-5-preview and nemotron-3-ultra; measure R-task_implementation + elapsed; reassign nim-coder's model
      on evidence · moves: R-task_implementation, O5, O3
- [ ] [B33] M Lane leases (R-I2) — lane.sh new writes .lease (owner run id, ts); pre-commit hook in the lane refuses commits from
      non-owner sessions while the lease is fresh; merge refuses while leased · done when: a non-owner commit in a leased lane
      fails without changing HEAD · moves: O3, O8
- [ ] [B34] S Baseline-aware gate (R-I6) — lane.sh gate runs tests on main and on the lane; fails only on NEW failures · moves: O3
- [ ] [B35] S Substantive progress + commit discipline (R-I4) — P2 counts only commits touching non-ledger files; P3 collector
      flags >400-line and >50-file commits; BRIEF bans `git add -A` (done) · moves: P2, P3, O3
- [ ] [B37] S Review reproduction rule (R-I10) — a CRITICAL/HIGH finding must include the command that reproduces it; un-reproduced
      findings are 'hypothesis'; feeds O4 true-positive accounting · moves: O4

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
