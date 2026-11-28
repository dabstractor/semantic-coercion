# Research swarm protocol — refill the backlog with evidence, not vibes

**Trigger** (any): BACKLOG has fewer than 3 open implementable items · a retrospective finds no thread to
pull · the operator asks · a lane reports "blocked, need a decision".
**Budget:** ≤ 25 min wall-clock, ≤ 6 children, read-only children (they may write only into their own
work-tree lane or return findings in the handoff). **Output:** ≥ 3 accepted BACKLOG items, or a written
statement of *why* nothing qualified (that is itself recorded — O7 must be measurable).

## The five lenses (run in parallel; each child gets the context pack below)

| lens | agent | looks at | must return |
|---|---|---|---|
| 1 internal evidence | nim-research | runs.jsonl, metrics_history.jsonl, git log, STATE/BACKLOG lessons, subagent artifacts, `pi_history`, crash logs | friction, repeated failures, idle capacity, metrics that regressed |
| 2 OSS / competitor landscape | nim-scout (web) | how other agent frameworks solve the same problem (AutoGPT, CrewAI, LangGraph, OpenHands, SWE-agent, Aider, pi extensions/skills ecosystem) | adoptable mechanisms with URLs |
| 3 academic | nim-research (web) | agent self-improvement, LLM eval design, metric design, self-healing schedulers, multi-agent coordination | testable ideas, with paper links |
| 4 failure / risk | nim-review | threat-model of the kit, swarm, providers, environment | failure modes NOT already in README's matrix, each with detection idea |
| 5 cost / effort | nim-planner | requests/tokens per lane, model choice per task, what to stop doing | cost per landed change; cheaper routing |

**Context pack** (pasted into every brief): the operator goal, autonomy/README.md, METRICS.md, BACKLOG.md,
STATE.md `lessons` + `blockers`, and the rule: *no item without evidence*.

## Candidate item format (what a lens returns; ≤ 10 per lens)
`- [ ] [R-<lens><n>] size Title — claim · evidence: <URL or file:line> · experiment: <one run, falsifiable> ·
moves: <METRICS ids> · thread-to-pull: yes|maybe|no`

## "Thread to pull" criteria (the parent applies all three)
1. Evidence from ≥ 1 independent source (not just the child's opinion).
2. An experiment that fits in one run (≤ 50 min) and can fail.
3. A named metric in METRICS.md that would move if the claim is true.

## Triage (parent, ≤ 10 min)
Dedupe → score each candidate `expected metric movement × confidence / size` → accept the top ≥ 3 into
BACKLOG `Next` (converted to `[Bn]` ids, `status: open`) → append rejected ones with a one-line reason to
`autonomy/research/TRIAGE-LOG.md`. `research_yield` (O7) = accepted / produced per swarm, and
implemented / accepted over time — both computable from BACKLOG + the log.

## Workflow template (parent runs this; fill the context pack)
```js workflow
const pack = `GOAL: …; read autonomy/README.md, METRICS.md, BACKLOG.md, STATE.md (lessons, blockers). No item without evidence.`;
const lenses = [
  ["internal", "nim-research"], ["landscape", "nim-scout"], ["academic", "nim-research"],
  ["risk", "nim-review"], ["cost", "nim-planner"],
];
const out = await runs.all(lenses.map(([k, agent], i) => ({
  key: k, label: `Research lens: ${k}`, agent,
  task: `briefId: research-<date>-${k}\nLens ${i + 1} of the research swarm protocol (autonomy/research/SWARM.md). ${pack}\nReturn <= 10 candidate items in the required format. Read-only; no file writes outside your own work tree.`,
})));
return out.map((r) => ({ lens: r.key, candidates: (r.output || "").slice(-3000) }));
```

## Rules
- Children never edit BACKLOG.md directly — the parent triages and writes.
- A lens that returns nothing evidence-backed says so explicitly; silence is a failure of the brief.
- Every swarm ends with a TRIAGE-LOG entry (date, lenses, produced, accepted, rejected + reasons).
