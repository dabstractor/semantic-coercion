# TOOLS — per-role tools, skills, docs, keys, and gap owners (BACKLOG B4, moves O6)

Companion to `autonomy/ROSTER.md`. Sources: agent definitions `~/.pi/agent/agents/*.md`, skills
`~/.pi/agent/skills/*/SKILL.md`, MCP wiring `~/.pi/agent/mcp.json`, keys `~/.pi/agent/auth.json`,
doc index `~/.pi-bolt/pi-bolt-linux-x64/docs/`. Sizes: S ≤ 1 run · M ≤ 1 day · L multi-day.

## Env / keys (whole swarm)

| key | where | used by | note |
|---|---|---|---|
| NVIDIA_NIM_API_KEY | `~/.pi/agent/auth.json` → key `nvidia`; re-captured by `autonomy/revive/install.sh` | every `nvidia-nim/*` model (nim-*) | brief rule (BRIEF step 4): if a nim-* spawn fails for a missing key, do the work directly and record it in `blockers` — never stall |
| Z_AI_API_KEY | env for `~/.pi/agent/mcp.json` servers `web_search` (127.0.0.1:8787/mcp) and `zread` (api.z.ai) | web-researcher, research process | both are `directTools`; curl fallback is sanctioned when they fail |
| OPENROUTER_API_KEY (optional) | settings.json free-tier fallbacks (`openrouter/nvidia/…:free`) | failover when NIM is degraded | not required for lanes |
| host deps | `agent-browser` CLI (`npm i -g`), `mdsel` CLI, git worktrees, `systemd-analyze --user` | browser/UI validation, md reading, lane helper, revive edits | mdsel + agent-browser ship as SKILL.md stubs |

## Skills inventory

Existing: **mdsel** (`~/.pi/agent/skills/mdsel/SKILL.md` — token-cheap markdown TOC/select; used by
spec-researcher via `skills: mdsel`), **agent-browser** (`skills/agent-browser/SKILL.md` — CDP
browser automation; `hidden: true`, loaded on demand). **pi-subagents is an extension, not a
SKILL.md** (`~/.pi/agent/extensions/subagent/`) — the brief/runId/native-completion mechanics live
in code, with no discoverable doc. **council-mode and agent-network do not exist** and are the two
missing swarm skills (specs below).

| skill | status | owner | size | one-paragraph spec |
|---|---|---|---|---|
| mdsel | exists | research, planning, intake | — | as shipped |
| agent-browser | exists | validation (UI/browser checks), review | — | as shipped |
| pi-subagents-doc | MISSING doc (extension exists) | comms/coordination — `nim-comms` | S | Thin SKILL.md pointer at `~/.pi/agent/extensions/subagent/` describing what the extension guarantees: parent-authored briefId, launch returns runId/workflowKey/childIndex, wake-on-completion with replay after restart, attention notices, and the supervisor-correlation rules from COMMS-PROTOCOL.md. Cite docs/sdk.md (`Prompting`, `Subscribing to events`) and docs/prompt-templates.md for the launch surface. Purpose: every role can read one page and know how to be a well-behaved child without re-deriving the protocol. |
| council-mode | MISSING | review — `nim-review` + `nim-critic` (ROADMAP R15/R16) | M | Seat N decorrelated reviewers (pairs drawn from nim-review/nim-critic) against one diff or brief, collect independent verdicts, and emit an agreement matrix (agree/disagree per finding with severity) plus a dissenting-opinion section. Seating rules must be declarative (who reviews what, how many seats, tie-break) and must record per-seat true positives so METRICS.md O4/R-review_<role> become computable; A/B against single-model review is the acceptance test (Phase 2 item 6). |
| agent-network | MISSING | comms/coordination — `nim-comms` | S | Document + constants for the cross-session mesh lane of COMMS-PROTOCOL.md: remote-pi `agent_send` unicast semantics, delivery ACK meaning "queued/delivered, not done", `briefId`/`correlationId` business threading kept separate from transport `re` threading, `deadlineAt` with one retry then Mattermost escalation, and the bounded processed-ID idempotency cache. Include a paste-ready envelope example matching the protocol's JSON shape so lanes B3/B7/B13 share one implementation. |
| lane-worktree | MISSING (B3 will land `autonomy/lane.sh`) | implementation — `nim-coder`/`nim-patcher` | S | Skill wrapper over `autonomy/lane.sh new|status|merge|clean`: create the lane, commit inside it, run the validator gate before merge, clean up after. Encodes the AGENTS.md lane rules (one writer per work tree, two writers never share a checkout, never edit main while a lane is open) as commands, so implementation agents cannot merge unreviewed work. |
| swarm-eval-probe | MISSING (ROADMAP R1/R2/R17) | metrics-collection — `nim-metrics` | M | The reproducible probe harness that turns "needs eval" into evidence: per-model task batteries (coding spot checks + tool-reliability checks) run against live NIM models, results appended to a scoreboard (model, task class, pass rate, TTFB, requests/task) feeding R-task_<role>/R-cost_<role> and the R1/R2 Phase-1 item. Acceptance: rerunning the same probe reproduces the same scoreboard rows. |

## Per-role tool / doc matrix

| role (process) | tools | skills | docs to read | keys | gaps (owner · size) |
|---|---|---|---|---|---|
| liveness (`nim-sentinel`, proposed) | bash, read, grep, systemd-analyze --user, journalctl, status.sh/install.sh | mdsel | autonomy/README.md, autonomy/revive/BRIEF.md, docs/environment-variables.md | NVIDIA_NIM_API_KEY (spawn), systemd user session | no liveness agent · parent · **M** |
| intake | read, grep, find, ls, bash, write (BACKLOG edits) | mdsel, swarm-eval-probe (for refill) | autonomy/BACKLOG.md, autonomy/METRICS.md, ~/.pi/agent/AGENTS.md | NVIDIA_NIM_API_KEY | BACKLOG parser + O1/O2 collectors unowned · nim-metrics · **M** |
| research | read, grep, find, ls, bash, mcp__web_search, mcp__zread, contact_supervisor | mdsel | ~/.pi/agent/ROADMAP.md, autonomy/METRICS.md, docs/codemode.md (non-LLM model use) | Z_AI_API_KEY, NVIDIA_NIM_API_KEY | none blocking — covered by nim-research/web-researcher | — |
| planning/breakdown | read, grep, find, ls, bash | mdsel, pi-subagents-doc | ~/.pi/agent/AGENTS.md, autonomy/BACKLOG.md, autonomy/revive/BRIEF.md | NVIDIA_NIM_API_KEY | intake briefs not templated · nim-planner · **S** |
| implementation | read, grep, find, ls, bash, edit, write, git worktree | lane-worktree, mdsel | autonomy/README.md (lane rules), autonomy/BACKLOG.md, target repo's build/test config | NVIDIA_NIM_API_KEY | lane.sh not landed (B3) · nim-coder · **M** |
| review | read, grep, find, ls, bash (read-only runs) | council-mode (MISSING) | ~/.pi/agent/AGENTS.md, autonomy/BACKLOG.md, docs/prompt-templates.md | NVIDIA_NIM_API_KEY | council seating + per-seat TP tracking · nim-review · **M** |
| validation | bash, read, grep, find, ls; may write build artifacts, never source | agent-browser (UI gates), mdsel | target repo's canonical gate discovery (package.json/Makefile/CI) | NVIDIA_NIM_API_KEY | browser gate not wired into autonomy validation · nim-validator · **S** |
| metrics-collection (`nim-metrics`, proposed) | bash, read, grep, find, ls, write (history + registry outputs only) | swarm-eval-probe (MISSING), mdsel | autonomy/METRICS.md, autonomy/STATE.md, autonomy/metrics.py | NVIDIA_NIM_API_KEY | no collector owner; O6 stuck · nim-metrics · **L** (breaks into per-metric collectors, B2) |
| packaging/skill (`nim-packager`, proposed) | bash, read, grep, find, ls, edit, write, git tag | mdsel | docs/skills.md, docs/packages.md, docs/extensions.md, autonomy/skill/* | NVIDIA_NIM_API_KEY | relocation test + fresh-install owner · nim-packager · **M** |
| comms/coordination (`nim-comms`, proposed) | bash, read, grep, find, ls, write (ledger only), subagent/supervisor channel, remote-pi mesh | agent-network (MISSING), pi-subagents-doc (MISSING doc), council-mode (escalation seating) | ~/.pi/agent/COMMS-PROTOCOL.md, ~/.pi/agent/comms-deep-dive.md, docs/sdk.md, docs/mcp.md | NVIDIA_NIM_API_KEY, Z_AI_API_KEY (Mattermost/webhook path) | mesh + idempotency doc, B13 governor owner · nim-comms · **M** |

## Gap register (every gap has an owner and a size)

| # | gap | owner | size | unblocks |
|---|---|---|---|---|
| G1 | no metrics-collection agent; O6 cannot reach 1.0 | nim-metrics (proposed) | L | O6, all R-task_* gates |
| G2 | no packaging agent / relocation test | nim-packager (proposed) | M | B11, Phase 3 gate, O2 |
| G3 | no comms agent; mesh + governor (B13) unowned | nim-comms (proposed) | M | B3, B7, B13, O5 |
| G4 | council-mode skill absent | nim-review + nim-critic | M | ROADMAP R15/R16, O4 |
| G5 | agent-network skill absent | nim-comms | S | cross-session lanes |
| G6 | pi-subagents has no SKILL.md doc | nim-comms | S | onboarding, child discipline |
| G7 | lane.sh / lane-worktree skill not landed | nim-coder | M | B3, one-writer-per-lane |
| G8 | swarm-eval-probe harness absent (R1/R2/R17) | nim-metrics | M | every "needs eval" model call in ROSTER.md |
| G9 | liveness watchdog has no agent owner | nim-sentinel (proposed) | M | L1–L4, quiet-worker doctrine |
| G10 | intake (BACKLOG pick) not automated; O1/O2 collectors pending | nim-metrics + nim-planner | M | O1, O2, O7 |

Every process in METRICS.md now has ≥1 role (5 filled, 3 partial, 2 proposed); every role has
tools + skills named; every gap has an owner and a size.
