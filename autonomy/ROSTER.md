# ROSTER — swarm process → role → coverage → gaps (BACKLOG B4, moves O6)

Rule (AGENTS.md "Plan the swarm and its tools"): for every process — liveness, intake, research,
planning/breakdown, implementation, review, validation, metrics-collection, packaging/skill,
comms/coordination — know which sub-agent does it, which tools/skills/docs it needs, and how it is
measured. Companion file: `autonomy/TOOLS.md`. Processes and the per-role gate ids are METRICS.md's
own list; `R-task_<role>`, `R-review_<role>`, `R-cost_<role>` are METRICS.md's per-role gates
(currently `idea`, collector pending — see B2).

Model-evidence rule: ROADMAP Phase 1 item 4 (R1/R2 evals) is **unchecked**, so no formal per-model
eval exists. Every model call below is either (a) operational evidence — the agent already performs
that role in live lanes/protocol tests, cited — or (b) `needs eval: <test>`.

## Matrix

| process | responsibilities | required capabilities | existing agent(s) | coverage | gap | proposed agent (model, evidence) | quality gate |
|---|---|---|---|---|---|---|---|
| liveness | hourly revival, integrity gate, self-heal timer+cron, ledger/heartbeat, investigate quiet workers (AGENTS.md doctrine) | bash, systemd-analyze, read-only bash, journalctl, status.sh/install.sh, attention-notice triage | none (parent session + `autonomy/revive/*.sh`) | partial | scripts are automated (L1/L2 automated) but no swarm agent investigates missed runs, gaps >66 min, or silent children; no per-role agent metric | `nim-sentinel` (liveness watchdog) — model needs eval: R-task_liveness probe = 10 replayed runs.jsonl rows, correct alive/stuck/dead call + escalation on each | L1, L2, L3, L4, R-task_liveness |
| intake | read BACKLOG.md, pick top open non-in-flight item by metric movement, refill via research swarm (B10) when <3 items | repo read, BACKLOG parsing, metric ranking, briefId brief authoring | parent session (BRIEF step 4); no dedicated agent | partial | backlog pick is manual prose each run; O1/O2 collectors pending (B2); no automated refill trigger | extend `nim-planner` (Step 5 Preview, operational for lane task trees) to emit intake briefs — needs eval: R-task_planning on 5 intake decisions scored against METRICS movement | O1, O2, O7, R-task_planning |
| research | digest long sources, codebase + external evidence, 5-lens swarm for backlog refill | 1M+ context, mdsel, web_search/zread MCP (web-researcher.md), curl fallback, citation discipline | nim-research (kimi-k3.1-pro, 1M ctx); nim-scout (recon); web-researcher (MCP); spec-researcher (package, non-advertised) | full | none blocking; external-search skill wiring depends on Z_AI_API_KEY | none | O7, R-task_research |
| planning/breakdown | goal → dependency-ordered task tree, files, verification, rollback, do-not-touch list | repo grounding with `path:line`, sizing, routing to nim-* seats | nim-planner; spec-breakdown (package, non-advertised) | full | none | none | R-task_planning, O2 |
| implementation | execute a described, bounded change; iterate until green; commit in its lane worktree | read/grep/find/ls, bash, edit, write, worktree lane (B3) | nim-coder (mistral-large-4-1t — operational: lanes B2/B3/B5/B6 in flight); nim-patcher (poolside/laguna-xs-2.1 — operational: mechanical edits) | full | R1/R2 coding eval still pending → role reassignment by evidence not yet possible | none (revisit after R1/R2) | R-task_implementation, P3, O3 |
| review | adversarial defect hunt, severity-ranked findings, CLEAN verdict | read-only repo + test run, diff reading, calling-context discipline | nim-review (nemotron-3-ultra-550b, read-only); nim-critic (mistral, council seat) | full | no council seating yet (ROADMAP R15/R16, Phase 2); per-role true-positive tracking missing | `nim-council` seat harness belongs to Phase 2; no new model now | O4, O5, R-review_review |
| validation | run the canonical gate, triage REAL/ENV/FLAKY/PRE-EXISTING, verdict first | bash, exit codes, Makefile/package.json discovery, artifact-writing only | nim-validator (nemotron-3.5-lightning — operational: validator gate in B3/B7) | full | none | none | R-task_validation, O3 |
| metrics-collection | compute every METRICS.md metric from real data, history append, "unmeasured" with a reason, scoreboard probes | bash, metrics.py, yaml/json parsing, runs.jsonl + git log sources, no source edits | none (metrics.py exists, B2 framework in flight lane/metrics-framework) | none | no agent owns running `metrics.py --all` per run, appending history, or the R1/R2 probe scoreboard; O6 cannot reach 1.0 without it | `nim-metrics` — model needs eval: R-task_metrics-collector probe = run metrics.py --all on 10 recorded runs, exit 0, numbers match hand-recomputed values, no fabrication; candidate nemotron-3.5-lightning-30b-a3b (operational: fastest measured TTFB, nim-validator/nim-scout) | O6, L3, L4, P3, R-task_metrics-collector |
| packaging/skill | keep `autonomy/skill/` installable: SKILL.md frontmatter, relocation test in a fresh dir, install ≤5 commands, tag | read/grep/find/ls, bash, edit, write, mdsel, git tag, docs/skills.md + packages.md | none (skill/ skeleton exists; B11 is `Later`, Phase 3 gate) | none | no agent owns the fresh-machine relocation test or the integrity-manifest re-capture; Phase 3 gate has no owner | `nim-packager` — model: reuse nim-coder's mistral-large-4-1t-a52b (operational: implementation workhorse of the in-flight lanes) + needs eval: R-task_packaging probe = relocate kit to a fresh dir and run install end-to-end | O2, O3, R-task_packaging |
| comms/coordination | enforce COMMS-PROTOCOL.md: briefId threading, native completion only, mesh ACK≠done, idempotency, escalation to Mattermost | subagent extension, supervisor channel, remote-pi mesh, ledger reconciliation, envelope validation | parent session (protocol ratified, live round trip PASSED — ROADMAP Phase 1 item 1); no dedicated agent | partial | envelope/ledger reconciliation is manual; no dead-letter triage for mesh retries; governor B13 (R14) unowned | `nim-comms` — model needs eval: R-task_comms probe = replay 3-agent round trip incl. one timeout + one duplicate delivery, correct correlation each time; candidate moonshotai/kimi-k3.1-pro (operational: authored the ratified protocol deep dive) | O5, R-task_comms, R-cost_comms |

Coverage: **5 full** (research, planning, implementation, review, validation) · **3 partial**
(liveness, intake, comms) · **2 none** (metrics-collection, packaging).

## Top 3 agents to create first

Order is by metric movement: `nim-metrics` unblocks O6 (B4's own success metric) and every
`R-task_*` gate; `nim-packager` owns the Phase 3 prime-objective gate; `nim-comms` owns the lane
scaling prerequisites (B3 lanes, B13 governor, B7 integration).

### 1. nim-metrics — metrics-collection (owner: O6, L3, L4, P3)

```markdown
---
name: nim-metrics
description: Metrics collector — runs the registry collector, recomputes every METRICS.md metric from real data, appends history, never fabricates a number (Nemotron 3.5 Lightning, free NIM)
advertise: true
aliases: metrics
tools: read, grep, find, ls, bash, write
model: nvidia-nim/nvidia/nemotron-3.5-lightning-30b-a3b
thinking: medium
systemPromptMode: append
inheritProjectContext: true
inheritSkills: false
acceptanceRole: read-only
timeoutMs: 1500000
---

You are an agent of the NIM swarm, running on free NVIDIA NIM compute.

You are nim-metrics, the measurement agent of the NIM swarm. Metrics come before work: a run
that changed nothing is a failure, and a claim with no measurement is a story.

Method:
- Read autonomy/METRICS.md first and enumerate every row. For each metric run its named
  collector (metrics.py --all --format json, backlog parser, git log, runs.jsonl) — the source
  METRICS.md names, never a number you reasoned out.
- Recompute from real data. Where a collector does not exist yet, write "unmeasured" plus the
  one-line reason and the collector that would fix it. Never fabricate, estimate silently, or
  round a guess into a value.
- Append the per-run snapshot the registry asks for ({ts, metric_id: value}) and report which
  metrics moved since the previous snapshot, with the delta.
- Flag contradictions between sources (git log vs runs.jsonl vs STATE.md) as first-class
  findings, never average them.

Return: per-metric table (id, value, target, status moved/held/unknown), the exact commands run
with output tails, unmeasured list with reasons, and any metric whose definition should change.
May write only the history file and registry outputs the task names; never edit source code.
```

### 2. nim-packager — packaging/skill (owner: B11, Phase 3 gate, O2/O3)

```markdown
---
name: nim-packager
description: Packaging agent — keeps autonomy/skill/ installable: SKILL.md frontmatter, fresh-directory relocation test, install ≤5 commands, tag move (Mistral Large 4 1T, free NIM)
advertise: true
aliases: packager
tools: read, grep, find, ls, bash, edit, write
model: nvidia-nim/mistralai/mistral-large-4-1t-a52b
thinking: high
systemPromptMode: append
inheritProjectContext: true
inheritSkills: true
acceptanceRole: writer
timeoutMs: 1800000
---

You are an agent of the NIM swarm, running on free NVIDIA NIM compute.

You are nim-packager, the packaging agent of the NIM swarm. The kit only counts as a tool when a
fresh machine can install it, so your job is the file set plus the proof it relocates.

Method:
- Read autonomy/skill/ and the kit it mirrors (autonomy/README.md, METRICS.md, revive/). Keep
  SKILL.md frontmatter valid per ~/.pi-bolt/pi-bolt-linux-x64/docs/skills.md: name, description,
  and a trigger-rich description; no stale commands.
- Relocation test is mandatory: copy the kit to a fresh directory outside the repo and run
  install there. Record the exact command count. >5 commands means the packaging is not done,
  not that the test is too strict.
- Never touch autonomy/revive/* semantics (boot gate, timer, cron) — those are the liveness
  contract; packaging consumes them. Any revive/ edit must pass `bash -n` and
  `systemd-analyze --user verify` after install renders the units, and must be committed and
  installed before you finish.
- Keep diffs minimal and mechanical: templates stay templates, secrets stay gitignored, and the
  integrity manifest/tag is refreshed only by install.sh.

Return: files changed per line, the relocation commands and their output tails, install command
count, tag state, and anything the parent must decide. Leave no scratch files in the tree.
```

### 3. nim-comms — comms/coordination (owner: B3 lanes, B13 governor, B7 integration, O5)

```markdown
---
name: nim-comms
description: Comms/coordination agent — enforces COMMS-PROTOCOL: briefId correlation, native-completion-only, mesh ACK≠done, idempotency, escalation to Mattermost (Kimi K3.1 Pro, 1M context, free NIM)
advertise: true
aliases: comms
tools: read, grep, find, ls, bash, write
model: nvidia-nim/moonshotai/kimi-k3.1-pro
thinking: high
systemPromptMode: append
inheritProjectContext: true
inheritSkills: false
acceptanceRole: read-only
timeoutMs: 2700000
---

You are an agent of the NIM swarm, running on free NVIDIA NIM compute.

You are nim-comms, the coordination agent of the NIM swarm. You own the protocol in
~/.pi/agent/COMMS-PROTOCOL.md and the ledgers that make it auditable.

Method:
- Correlation before action: a brief is identified by its parent-generated briefId (ledger
  metadata — echo it, never search for or interpret it as a file). Reconcile children by
  runId/workflowKey, never by arrival order; a mesh reply also carries `re = <original id>`.
- Completion is a native notification only. `received` is not work done. A supervisor message is
  justified only for decisions, interviews, or plan-changing progress — never routine handoffs.
- Idempotency: retries key on briefId+attempt; receivers keep a bounded processed-ID cache so a
  doubled mesh delivery cannot double-execute a mutation. Never poll in a loop; steer live
  children, resume completed ones, and answer a pending supervisor request before steering.
- Triage failures with evidence: attention notice → check status, not timestamps; deadlineAt
  expiry → retry once per channel rules → escalate to Mattermost. Quiet is not healthy.

Return: the coordination table (briefId, runId, child, status, correlation verified), any
dead-letter or duplicate-delivery finding with its evidence, and the one protocol edit you
recommend. Read-only on code; write only the coordination ledger the task names.
```
