# BACKLOG — the single ordered list of ideas to implement (never let it run dry)

Read this first in every invocation. Pick the top item that is `open`, not `in-flight`, fits the budget, and
has the highest expected metric movement; implement it (in a work-tree lane if it writes files); measure; commit;
update this file. Fewer than 3 open implementable items → run a research swarm (B10 protocol) to refill it.
Sizes: S ≤ 1 run · M ≤ 1 day · L multi-day (break down further before starting). Format:
`- [ ] [ID] size Title — what · done when: … · moves: METRICS ids · status: open|in-flight(<lane>)|blocked(<why>)`

## Now (this wave — in flight)
- [ ] [B2] M Metrics framework v1 — registry (`metrics/registry.yaml`) driven collector for every `defined`
      metric in METRICS.md, history snapshots, `metrics.py --all --format json|md`, trend in status.sh, tests ·
      done when: every metric with a collector computes from real data, unmeasured ones say why, history appended
      per run, tests pass · moves: O6, L3, L4, P3 · status: in-flight(lane/metrics-framework) — NO WORK YET
- [ ] [B3] S Lane helper — `autonomy/lane.sh new|status|merge|clean` wrapping git worktrees with a validator
      gate before merge · done when: create → commit in lane → merge (gate passes/fails correctly) → clean, with
      tests · moves: O3, O2 · status: in-flight(lane/worktree-helper) — GATE PASSED, ready for parent merge
- [ ] [B4] M Roster + tools matrix — `ROSTER.md` (process → role → existing nim-* coverage → gaps → proposed
      agents with model-by-evidence) and `TOOLS.md` (per role: tools, skills, docs, env) · done when: every
      process has ≥1 role, every role has its tools/skills named, every gap has an owner · moves: O6 ·
      status: in-flight(lane/roster-tools) — COMMITTED, ready for parent merge
- [ ] [B5] M Legacy MDD audit — `docs/MDD-LEGACY-AUDIT.md`: reusable assets in ~/projects/mdd (task queue,
      reconcile, cycle semantics, specs), what broke and why, migration plan into this kit · done when: each
      asset marked keep/port/drop with evidence · moves: O3 · status: in-flight(lane/mdd-audit) — NO WORK YET
- [ ] [B6] S GOVERNANCE.md review — 47 rules written by an unattended run: contradictions with AGENTS.md,
      unmeasurable rules, missing doctrine (never-idle, metrics-first, research swarm, work-tree lanes) ·
      done when: exact edits proposed as a patch · moves: O4, O5 · status: in-flight(lane/governance-review) — COMMITTED, ready for parent merge
- [ ] [B7] M Integrate B2–B6 — validator gate, merge to main, re-run install.sh (tag), update STATE/BACKLOG ·
      done when: main is green, tag moved, status HEALTHY · moves: O1, O3 · status: blocked(parent integrates after
      lanes B2–B6 land and pass review; do NOT merge partial lanes from an hourly run)

## Next
- [ ] [B8] M Task-queue model — port the legacy MDD task queue into this kit: backlog items become tasks with
      acceptance criteria + target metric delta; reconcile orphans; progress enforcement already exists ·
      done when: BRIEF step "pick one objective" reads the queue; stale leases recovered after a crash · moves: O1 ·
      status: blocked(until lane/mdd-audit lands its detailed queue design — do not start from the legacy code)
- [x] [B9] S Never-idle loop — landed in BRIEF.md step 11 + ~/.pi/agent/AGENTS.md doctrine (2026-11-28T08:40Z);
      done when L4 shows ≥3 consecutive runs with budget_utilization ≥ 0.3 (collector pending, B2) · moves: L4
- [ ] [B10] M Research swarm protocol — `research/SWARM.md` + workflow template: 5 lenses (internal evidence,
      OSS/competitor landscape, academic, failure/risk, cost/effort) → BACKLOG entries with evidence and a
      "thread to pull" verdict · done when: one swarm run produces ≥3 accepted items (O7 measurable) · moves: O7 ·
      status: in-flight(interactive session 2026-11-28)
- [x] [B12] S Daily digest — autonomy/digest.sh + BRIEF step 12 (≤1 post/23h via the hourly run) ·
      done · moves: O9
- [ ] [B13] S Rate governor (ROADMAP R14) — fleet-wide ≤ 20–25 req/min, 429 → 60 s pause; needed as lanes scale ·
      done when: a 30-request burst trips nothing · moves: R-cost
- [ ] [B16] S Semantic-coercion research triage — 26 untracked research files from 2026-11-25: commit as WIP,
      write the P2 plan (what exists, what the PRD asks next) · done when: tree clean, plan in docs/ · moves: O2
- [ ] [B17] M Skill packaging v2 — autonomy/skill/ is a FORK of revive/ (install.sh + BRIEF.md drifted within 3h;
      its 04:05 relocation test wrote a non-JSON line into the live ledger, i.e. it shared the live state dir).
      Make it GENERATED: `autonomy/package_skill.sh` renders skill/ from revive/* + templates and fails if skill/
      differs from the rendered output; relocation test runs with SC_REVIVE_STATE=$(mktemp -d) and an isolated
      session dir, never the live ledger/lock; SKILL.md validated against the pi skills doc format · done when:
      identity test + isolated relocation test pass in CI · moves: O3, O2 · status: open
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
