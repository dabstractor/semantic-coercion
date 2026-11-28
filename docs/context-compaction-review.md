# Working-Context Compaction for Long-Horizon Agents — Literature Review

**Task:** MDD Task 19 (research) · **Prepared by:** nim-research · **Date:** 2026-11-25
**Relevance:** MDD orchestrator architecture — durable SQLite state DB, 20-minute bounded cycles, fresh context per cycle from `mdd packet`, append-only records + FTS search.

**Evidence basis:** arXiv abstracts + full-text HTML (v1/v2 as noted), retrieved 2026-11-25 via the arXiv API. A strict API query `"context compression" AND llm` returns 128 results (the looser interface search cited in the task detail reports ~958); the 40 most recent were screened and the highest-signal agent-relevant papers are covered below. All quantitative claims are from the papers; interpretation is labeled **INFERENCE** where it goes beyond them.

---

## Executive summary

1. **LLM-summarized compaction is lossy *and* distorting, even for frontier models.** CompAct-Bench: from trajectories that were 100% solvable pre-compaction, post-compaction continuation accuracy averages 56.7% (best model, Claude Opus 5: 68.5%) at a 10% retention target. Damage is not only omission: summaries flip unresolved hypotheses into "settled" conclusions and reopen resolved questions.
2. **Compression makes agents loop.** DeLoop: loop rate (exact repeated tool call, byte-identical observation) rises from 29.0% (full history) to 57.3% under 4,096-token summarization, with >3.5× more looping actions per task. Summaries that keep an explicit action ledger *still* loop at 52–63%. This is the direct analog of MDD's cross-cycle "dead-state" risk.
3. **Lossless log + on-demand search beats summarization for recall.** GrepMem ("Forget Freely, Grep Later"): 95–97% recall accuracy vs ≤21% for summarization/masking, at token costs within ~6% of summarization and 29% of structured memory (MemGPT).
4. **MDD's core design is validated by this literature.** A durable, append-only, searchable state DB plus disposable per-cycle context ("no agent context is ever load-bearing") is essentially the GrepMem recipe, with `mdd packet` as a deterministic (mechanical, not LLM-summarized) compaction — the one regime Compact-Bench shows is safest (mechanical extraction retains 79.1% of recurring details vs ≤16.0% for LLM summaries).
5. **Residual risks are specific and addressable:** (a) the packet's recency windows (last-20 activity, last-10 records) are topic-blind and can starve old-but-load-bearing lessons; (b) nothing *forces* the orchestrator to search the DB before dispatching, and untrained models re-issue work even when the record is present (16.5%) — far more when it is absent (53.3%); (c) any future move to LLM-summarize the packet would import CompAct-Bench's distortion failure modes.
6. Recommended countermeasures (mechanical, no new models): grep-before-dispatch discipline, epistemic-status hygiene in records, a redundancy/re-dispatch metric, lesson pinning in the packet, and persist-then-compact rules for long worker sessions.

---

## Method taxonomy

| # | Family | Representatives | Mechanism | Lossless? | Index / extra model? | Measured outcome (source) | Key limitation |
|---|--------|-----------------|-----------|-----------|----------------------|---------------------------|----------------|
| 1 | Recency truncation / masking | Observation masking (Lindenbauer et al.); default harness truncation | Drop or placeholder old tool outputs, keep recent window | No | No | ≤21% recall accuracy (GrepMem, ContextBench) | Topic-blind: discards old-but-relevant, keeps verbose-but-irrelevant recent (PACMS) |
| 2 | Prompted LLM summarization | SUPO; harness auto-compact; production agents | Rewrite history into a summary, resume from it | No | No (same LLM) | 46.0–68.5% post-compaction accuracy, avg 56.7% (CompAct-Bench); loop rate 57.3% (DeLoop) | Omits *and* distorts task state; amplifies loops; recurring-detail retention ≤16% (Compact-Bench) |
| 3 | Trained text compressors | LLMLingua-2, ACON, FlexComp | Token pruning / learned soft memory tokens | No | Yes (trained compressor) | Loop rate 46.3–46.7% (DeLoop, still ≫ 29.0% full history); FlexComp: 266× compression retaining ~98% of mild-ratio accuracy | Fixed ratio per model (FlexComp fixes via Matryoshka training); query-blind in many variants |
| 4 | Latent / in-model compression | Coca-Cola (tool outputs→latent tokens), ASTC (agentic soft tokens via GDN-attention) | Compress into embedding-space tokens; action-preserving training; model-native recurrent absorption | No (action-sufficient) | Coca-Cola: training; ASTC: architecture-specific, training-free | Coca-Cola: 70–89% token cut, 24–56% runtime cut, improved QA success; ASTC: ≤59.84% fewer attention pairs at ≥ uncompressed accuracy | Needs model access or specific architectures; exact values lost unless kept as hard tokens (ASTC keeps them) |
| 5 | Structured external memory | MemGPT/Letta, ReConMem | Curated memory store, manager decides writes, retrieval by query | No (lossy at write time) | Yes (index + manager) | MemGPT ≈50% Log Triage vs GrepMem 95.3%; 8.60M vs 2.51M tokens on ContextBench (GrepMem) | Write-time decisions before future needs are known; highest token cost |
| 6 | Selective retrieval at prompt assembly | PACMS (submodular selection), FOCUS (causal decision preservation) | Treat turns + memory + tool outputs as one pool; select by relevance or causal influence at assembly time | Per-prompt lossy, source retained | PACMS: pluggable engine; FOCUS: test-time probes, no training | FOCUS: −48% peak context, −73% dependency, +8.9pp task success vs uncompressed | Selection signal quality bounds it; test-time compute cost |
| 7 | Lossless log + on-demand search | **GrepMem** (append-only plain-text log + regex grep); **MDD state DB + FTS** | Keep everything; compact the *working* context freely; recall by search when needed | **Yes** | **No index, no extra model** (regex; MDD: SQLite FTS) | 95–97% ContextBench recall; +8.8pp over SUPO on BCP-Multi; 29% of MemGPT's tokens | Agent must be trained (or prompted) to actually search; 2.3× tokens vs SUPO on adversarial long streams (~19 greps/traj) |
| 8 | Loop-targeted policy training | **DeLoop** (DPO on self-mined loop pairs) | Looping action = negative, first later non-looping action = positive; no rewards/judges | Orthogonal (fixes the policy, not the memory) | One training run | Loop rate 57.3%→6.1%; steps 15.00→4.67/task; tokens −47% (Qwen3-8B CodeGym) | Requires training; MDD uses prompted frontier models, so the *behavioral* lessons matter more than the method |

**Reading for MDD:** families 1–2 are what most agent harnesses do by default; family 7 is what MDD already is. The literature's sharpest result is that *combining* a freely-compactable working context with a lossless searchable log (7) dominates pure lossy compression (1–2) on recall at comparable token cost.

---

## Benchmarks and metrics for compaction quality

| Benchmark | What it measures | Protocol | Key metric(s) | Headline result |
|-----------|------------------|----------|---------------|-----------------|
| **CompAct-Bench** (2611.25673) | Downstream effect of working-context compaction | Insert compaction boundary (25/50/75% of a *successful* trajectory), compress prior context with model under test, same executor continues; controlled retention ratios via iterative ratio-adjustment (default 10%); BrowseComp + SWE-bench + CompanyBench | Post-compaction task accuracy; unit-level preserved/omitted/distorted (69.1% / 25.3% / 5.6%) | 46.0–68.5% accuracy (avg 56.7%) from 100% solvable; failures from *distorted state*, not just omission |
| **Compact-Bench** (2610.31710) | What a specific history replacement costs coding agents | Pair full-history vs summary-only continuations from a shared repo state; 35 SWE-bench repairs, 146 agentic sessions, 106 production chains; 14 summarizer backbones × 5 prompts | Damage (lost successes vs full-history); recurring-detail retention | Stable damage 5–64% of 22 full-history successes; LLM summaries retain ≤16.0% recurring details vs **79.1% mechanical extraction** |
| **GACC-Bench** (2610.21893) | Goal-adaptive retention | Compressor gets source + goal + budget (questions withheld); fixed reader answers 2,571 questions over 500 goals / 281 doc & agent-trace contexts, human-reviewed | Per-goal all-question coverage | Best of 10 LLM compressors still far below full context; goal conditioning helps, mismatched goals hurt |
| **ContextBench / BCP-Multi / AMA-Bench** (GrepMem, 2611.25123) | Recall after 25–27 compactions/episode; long-stream recall | Five strategies trained with identical RL recipe (Qwen3.5-9B): ReAct, masking, SUPO, MemGPT, GrepMem | Recall accuracy; tokens; calls | GrepMem 95–97% vs ≤21% lossy baselines; MemGPT ≈50% (Log Triage) at 3.4× GrepMem's tokens |
| **CodeGym loop-rate protocol** (DeLoop, 2610.19376) | Looping under compression | Loop = repeated tool call with byte-identical observation; measure share of tasks with ≥1 loop, looping actions/task, steps, tokens, success | Loop rate; steps/task | 29.0% → 57.3% (summarization); ledger summaries 52–63%; DeLoop-trained 6.1% |
| **Execution-cost protocol** (Beyond Token Savings, 2609.32961) | Token/latency/cost tradeoffs | ~35,000 runs; 3 open-weight models; SWE-bench Verified + Terminal-Bench 1.0; vary *what/when/how-much* to compress | Success, tokens, end-to-end latency, cost | ⅓ the tokens can take **20–80% longer**; similar-success policies solve *different* tasks |

**INFERENCE (metric guidance for MDD):** the field has converged on evaluating compaction by *downstream continuation success*, not by retention ratio or token savings; DeLoop adds loop rate as a first-class metric. Token savings alone are explicitly misleading (Beyond Token Savings; gateway cost-attribution study: tool-schema filtering is the only unambiguously positive cost lever, ~21–57K tokens/turn, while content compression saves ~2%/turn).

---

## Key findings per paper

### 1. CompAct-Bench (arXiv 2611.25673, Nov 2026) — the named benchmark
- Protocol: compaction boundaries inserted into *successful* trajectories at 25/50/75% progress; the model under test compresses the preceding working context; the *same executor* continues. Retention ratio controlled (default 10% character-level; realized median 0.0986, 86.7% within tolerance).
- Post-compaction accuracy across compactors: **46.0–68.5%, average 56.7%** — from trajectories that were fully solvable pre-compaction. Claude- and GPT-family strongest; Claude Opus 5 best at 68.5%.
- Unit-level audit: 69.1% of information units preserved, 25.3% omitted, **5.6% distorted**. Six error types: critical omission, factual distortion, **premature commitment** (hypothesis stated as settled), **lost resolution** (resolved question reopened), progress/state loss, constraint/goal distortion.
- Two failure pathways: *omissions* → repeated work and budget exhaustion; *distortion* → tentative evidence becomes conclusions → **premature termination**.
- Coding-specific: when task progress is externally persistent (repo state), the compacted memory mainly needs to carry "prior decisions, rejected alternatives, and unresolved next steps" — at the 50%/75% boundaries, adding the memory raises continuation accuracy from 58.1%→72.7% and 71.9%→86.1%.
- **Takeaway:** compaction quality is a *distinct LLM ability*, still unsolved; epistemic status (what is confirmed/rejected/unresolved) matters as much as factual content.

### 2. Compact-Bench (arXiv 2610.31710, Oct 2026) — companion coding-agent benchmark
- Pairs full-history vs summary-only continuations from a shared repository state; 35 SWE-bench repairs, 146 agentic sessions, 106 production compaction chains; 14 summarizer backbones, 5 prompting strategies.
- Stable damage: **5–64% of the 22 full-history successes** lost, depending on backbone (Claude Opus 4.8 preserves most; DeepSeek-Flash damages most). One repair is damaged by 13/14 backbones; another by all 5 prompts — some content is systematically hard to preserve.
- **LLM summaries retain at most 16.0% of recurring details, vs 79.1% for mechanical extraction**; production summaries retain 15.7% at the first boundary.
- **Takeaway:** for state that must survive compaction, deterministic/mechanical extraction dominates LLM summarization; "retaining relevant information" alone does not ensure successful continuation — *progress* must be preserved.

### 3. Forget Freely, Grep Later / GrepMem (arXiv 2611.25123, Nov 2026)
- Mechanism: append-only **plain-text log of the agent's complete history** + a **regular-expression search tool** for on-demand recall. No embeddings, retrieval index, memory extraction, or additional models. Working context is still compacted via SUPO-style summarization — but the *original history is never destroyed*.
- Trained Qwen3.5-9B with the same RL recipe under five strategies (ReAct, masking, SUPO, MemGPT, GrepMem).
- Results: **95–97% accuracy on ContextBench vs ≤21%** for summarization (SUPO) and masking; MemGPT ≈50% on Log Triage at 3.4× the token cost. BCP-Multi: 46.9% vs SUPO 38.1 (+8.8pp). 25–27 compactions per episode — findings remain recoverable after *repeated* summarization.
- Costs: only +6% tokens vs SUPO on BCP-Multi; 29% of MemGPT's tokens on ContextBench; worst case 2.3× SUPO on adversarial AMA-Bench streams (~19 greps/trajectory). After RL, on streams whose answers are derivable from recent state, all strategies converge within 1.2pp.
- **Takeaway:** losslessness lives in the *log*, not the working context. Compact freely; grep later.

### 4. DeLoop (arXiv 2610.19376, Oct 2026) — ⚠️ the critical risk paper
- Definition: a **loop** = a repeated tool call whose canonical form appeared earlier in the episode and returns a byte-identical observation. Loops appear natively in Qwen, Llama, and Gemini agents.
- **Compression amplifies loops:** Qwen3-8B on CodeGym loops in 29.0% of tasks with full history vs **57.3% under 4,096-token summarization**, with >3.5× more looping actions per task. Of the 57.3%, 25.2pp come from calls *still in context* and 32.1pp from summarized-away calls — compression adds the second category.
- **Loops predict failure:** looping runs fail 59.5% on average vs 33.4% for loop-free runs, across six Qwen/Gemini models.
- **Ledgers don't fix it:** summaries that keep an explicit trace/ledger of every executed call still loop at **52.0–62.7%** (vs 57.3% standard summarization). Trained compressors (ACON 46.3%, LLMLingua-2 46.7%) also stay far above the 29.0% full-history floor.
- **Blockers don't fix it:** a duplicate-blocker that refuses repeated calls and returns their earlier result leaves the tendency intact (agent still *proposes* the already-executed call in 71.3% of tasks vs 69.8% without the blocker).
- Re-issue probes (untrained model): merely *proposing* an action earlier does not stop re-issuing it (73.9% ≈ 73.7% never-executed); a stated observation lowers re-issue to 29.0%; **the agent's own execution record present: 16.5%; record deleted: 53.3%**.
- DeLoop fix: DPO on self-mined preference pairs (looping action = negative, first later non-looping action = positive; no task rewards, gold answers, or judges) → loop rate **57.3%→6.1%**, steps/task 15.00→4.67, tokens −47%, success preserved; Qwen3-32B success 37.7%→44.8%. Robust across 7 memory policies (4.7–12.8% vs baseline up to 65.3%) and transfers cross-domain (BrowseComp-Plus loops 22.4%→1.2% with mixed training pairs).
- **Takeaway:** the *policy*, not the memory format, ultimately breaks loops; but record-presence/absence is the biggest single lever for untrained policies.

### 5. Other high-signal papers (from the arXiv "context compression llm" search)
- **GACC-Bench (2610.21893):** goal-conditioned compression consistently beats goal-agnostic; mismatched goals actively hurt. Compress *toward the goal*, not by recency.
- **FOCUS (2609.37590):** training-free, test-time compression that keeps only interactions that *causally shaped later decisions* — cuts peak context 48% and *improves* success by up to 8.9pp. Decision-relevance beats recency as a selection criterion.
- **Beyond Token Savings (2609.32961):** ~35K runs; fewer tokens ≠ faster or cheaper (⅓ tokens → 20–80% longer on Terminal-Bench); compression policies must be tailored to task+model; same policy, different models → different results.
- **Coca-Cola (2611.06500):** compress tool observations into latent tokens aligned to preserve next-action distributions — 70–89% token cut with improved success (needs model access/training).
- **ASTC (2610.41291):** model-native soft tokens carry *absorbed* context; **exact values retained as hard tokens** — the "keep verbatim what is decision-critical" principle, in-model.
- **PACMS (2606.20047):** recency truncation is *topic-blind* — the defining failure for agents that must recall across many turns; proposes relevance-based selection over a unified pool (turns + memory + tool outputs) at prompt-assembly time.
- **Survey, From Long Context to Selective Memory (2610.21165):** reframes compression as memory management with a lifecycle (write/offload/recall/materialize/evict/consolidate/forget) and a budgeted cost model; central question is *which information participates in inference, when, in what form* — i.e., an architecture question, exactly MDD's frame.
- **When Summaries Distort Decisions (2606.29251):** "information fidelity" — compression fails when it *changes the decision* the source supports; fluent, plausible summaries still flip decisions via decontextualization; proposes multi-candidate compression + disagreement audits.
- **Cost attribution of compression gateways (2609.22114):** in real multi-turn sessions, tool-schema filtering (fixed 21–57K tokens/turn) is the only reliably positive cost lever; content-compression savings accumulate quadratically (~3350·N²) but start at ~2%/turn; benchmarks showing "quality-preserving compression" do not imply saved money.

---

## Risk assessment for the MDD orchestrator

MDD's relevant facts (from `specs/mdd-cli-spec.md`, `prompts/ORCHESTRATOR-CYCLE.md`, `STATE.md`): every 20 minutes a bounded cycle runs with a **fresh context**; `mdd packet` (goal, objectives, open/leased/blocked tasks, failed_recent=10, active metrics, recent_activity=20, recent_records=10, open decisions, report status) is the entire working state; the DB holds append-only records with FTS search and supersede-not-overwrite; task claims are atomic with attempts counters; reconcile recovers stale leases; the cycle prompt says "never assume a previous worker finished — verify against the filesystem and DB" and "consult `mdd record list --kind lesson` when diagnosing."

### R1 — Cross-cycle re-dispatch loops (the "dead-state" risk) — **HIGH**
- **FACT:** DeLoop — summarization raises loop rate 29.0%→57.3%; looping runs fail ~2× more often (59.5% vs 33.4%) (2610.19376). CompAct-Bench — lost resolution causes "reopening a resolved question" and "repeating completed work"; omissions cause "repeated work and budget exhaustion" (2611.25673). Compact-Bench — recurring details are exactly what LLM summaries drop (≤16% retained) (2610.31710).
- **FACT:** DeLoop's re-issue probes — with the execution record *present*, untrained models still re-issue 16.5% of the time; with it *deleted*, 53.3% (2610.19376, Table 25/app. I).
- **MDD mapping (INFERENCE):** each MDD cycle is an agent continuing a task from a compressed view (the packet). The analog of a DeLoop loop is a cycle that re-dispatches work already recorded as done — wasted worker-lanes, burned task `attempts`, duplicate records. MDD is *better positioned* than a summarizing agent (full history is in the DB, never destroyed), but the packet's bounded recency windows mean the prior-result record is effectively "deleted" from working view unless the orchestrator searches. Expect untrained-model behavior: significant re-issue when the result is not visible in the packet and not grepped.
- **Existing MDD mitigations:** task status + atomic leases + attempts (hard guard against re-*claiming*); `activity list --since` check; verify-against-artifacts rule. **Residual gaps:** (a) knowledge/research questions have no task row or done-bit — re-research is unguarded; (b) the activity/records check is prompt-encouraged, not enforced; (c) DeLoop shows a hard *blocker* doesn't fix the tendency (71.3% vs 69.8%) — guards must surface the prior *result*, not merely refuse the action.

### R2 — Topic-blind recency windows in the packet — **MEDIUM**
- **FACT:** PACMS — recency truncation discards old-but-relevant facts and keeps verbose-but-irrelevant recents; this is the defining failure of agents that must recall across turns (2606.20047). GACC-Bench — goal conditioning consistently improves retention; mismatched conditioning hurts (2610.21893). GrepMem — after 25–27 compactions, recall survives *only* because the full log stays searchable (2611.25123).
- **MDD mapping (INFERENCE):** `recent_records(10)` / `recent_activity(20)` are recency windows. A lesson recorded three days ago ("provider X silently truncates long prompts") is invisible to every packet until something fails and the orchestrator is *already diagnosing*. The lesson-consultation rule is reactive, not proactive.

### R3 — Epistemic distortion if the packet is ever LLM-summarized — **HIGH (if adopted) / LOW (today)**
- **FACT:** CompAct-Bench — 5.6% of units are *distorted*; premature commitment and lost resolution are the error types most associated with early failure and unverified commitment (+10.5pp with constraint/goal distortion) (2611.25673). Compact-Bench — mechanical extraction retains 79.1% of recurring details vs ≤16.0% for LLM summaries (2610.31710). When Summaries Distort — plausible summaries flip decisions (2606.29251).
- **MDD mapping (INFERENCE):** today `mdd packet` is deterministic field extraction — the safe regime. The risk is *future temptation*: when records grow, someone will propose an LLM-generated "state summary" in the packet. That imports CompAct-Bench's failure modes directly: "metric validated" (was: proposed), "task done" (was: partial). MDD's supersede-not-overwrite records and self-contained-plain-English rule are the correct fidelity guardrails — keep summarization out of the packet assembly path.

### R4 — Within-session worker compaction — **MEDIUM**
- **FACT:** DeLoop's loop amplification applies within a session whenever the harness compresses a growing worker context (2610.19376). FOCUS/ASTC — decision-preserving selection and keeping exact values as hard tokens mitigate (2609.37590, 2610.41291). CompAct-Bench — coding agents mainly need "prior decisions, rejected alternatives, unresolved next steps" carried across a boundary (2611.25673).
- **MDD mapping (INFERENCE):** long worker sessions (nim-research on 1M-ctx Kimi; nim-coder iterating on tests) can hit context limits mid-task; any auto-compaction there re-creates R1 *inside* a session. MDD's bounded-task policy and "checkpoint before risky work" already help; the missing piece is instructing workers to persist intermediate findings to the DB at milestones so in-context state is never load-bearing.

### R5 — Cost illusion — **LOW**
- **FACT:** Beyond Token Savings — ⅓ tokens can cost 20–80% more wall-clock (2609.32961); gateway study — quality-preserving compression ≠ saved money; schema filtering is the reliable lever (2609.22114).
- **MDD mapping (INFERENCE):** MDD's per-cycle fresh start already bounds context cost; the dominant token sink is re-reading large artifacts, which MDD already mitigates via scout/grep delegation and the "conserve your own context" style rule. Do not adopt in-context compression for cost reasons without measuring cycle outcomes.

### R6 — Retention-budget control — **LOW**
- **FACT:** CompAct-Bench — compactors' realized ratios drift outside tolerance once targets exceed ~20–40% (2611.25673).
- **MDD mapping (INFERENCE):** only relevant if the packet ever gets a token budget; if so, monitor realized packet size, since "≤N tokens" targets are not self-enforcing even for frontier models.

### What the literature *validates* about MDD's current design
- **FACT:** GrepMem's winning architecture — freely disposable working context + lossless append-only log + search — is structurally what MDD implements (context destroyed every cycle; DB is append-only with FTS). STATE.md's "no agent context is ever load-bearing" is the same principle.
- **FACT:** Compact-Bench's mechanical-extraction result endorses a deterministically assembled packet over LLM summarization.
- **INFERENCE:** MDD should treat itself as a GrepMem-class system and invest in *search behavior and record salience*, not in better summarization.

---

## Recommended next steps for the MDD architecture

1. **Grep-before-dispatch discipline (addresses R1, cheapest first).** Add to the cycle prompt (versioned prompt change per M7): before creating or claiming any research/knowledge task, the orchestrator must run `mdd record search` on the task's key terms and check `mdd activity list` for prior dispatches of the same subject; a hit means absorb the prior result, not re-run it. DeLoop's record-present vs record-deleted gap (16.5% vs 53.3% re-issue) is the evidence that *surfacing the prior outcome* — not just blocking the action — is the effective lever.
2. **Epistemic-status hygiene in records (addresses R3 at the source).** Require record bodies to tag status explicitly — e.g., `[RESOLVED]`, `[UNRESOLVED]`, `[VERIFIED]`, `[REJECTED-ALTERNATIVE]` — mirroring CompAct-Bench's finding that epistemic status (confirmed / rejected / hypothesized / unresolved) is what compaction destroys first, and that coding continuations need exactly "prior decisions, rejected alternatives, and unresolved next steps."
3. **Make lessons load-bearing in the packet (addresses R2).** Add a deterministic section to `mdd packet`: the N most recent `kind=lesson` records regardless of age (and/or lessons flagged `pinned`). Mechanical extraction only — no LLM summarization (Compact-Bench). This converts MDD's reactive "consult lessons when diagnosing" into proactive salience.
4. **Add a redundancy metric (makes R1 measurable).** Track *re-dispatch rate*: fraction of cycles that dispatch work already recorded as done (detectable deterministically from `activity` + `records` overlap, or flagged by the verifier). Metric definition per MDD rules: what it measures, why, cost, how it could be gamed (e.g., vague task titles defeat keyword matching — so also enforce distinctive task titles). DeLoop used loop-share as its primary metric; this is the MDD analog.
5. **Persist-then-compact for long worker sessions (addresses R4).** Worker prompt guidance: on any long investigation, write intermediate findings to `mdd record add` at milestones *before* context pressure, and keep exact values of decision-critical state verbatim in the record (ASTC's "exact values as hard tokens" principle). If the harness ever auto-compacts a worker, the DB record — not the compressed context — carries the state forward.
6. **Keep `mdd packet` mechanical, permanently (addresses R3).** Record a standing decision: packet assembly is deterministic field extraction; any LLM summarization of DB state into the packet requires an explicit capability-change decision with evidence (CompAct-Bench/Compact-Bench numbers above are the counter-evidence).
7. **Optional, later: deterministic loop alarm.** A DeLoop-style exact-repeat detector over `activity` (canonical action + identical result summary) that posts an alert when a cycle re-issues prior work — an alarm, not a blocker (DeLoop: blockers don't fix the tendency, 71.3% vs 69.8%).

---

## References (all arXiv, retrieved 2026-11-25)

- CompAct-Bench: *A Benchmark for Working-Context Compaction in Long-Horizon Agent Tasks* — [2611.25673](https://arxiv.org/abs/2611.25673) (v1, 2026-11-19)
- Compact-Bench: *Measuring What Context Compaction Costs Long-Horizon Coding Agents* — [2610.31710](https://arxiv.org/abs/2610.31710) (v2, 2026-10-22)
- GrepMem: *Forget Freely, Grep Later: Lossless, Index-Free Memory for Long-Horizon LLM Agents* — [2611.25123](https://arxiv.org/abs/2611.25123) (v1, 2026-11-18)
- DeLoop: *Repeated Actions as Self-Supervision for Long-Horizon Agents* — [2610.19376](https://arxiv.org/abs/2610.19376) (v1, 2026-10-14; Google/BU/UW/USC/Google DeepMind)
- GACC-Bench: *Benchmarking Goal-Adaptive Context Compression Ability across LLMs* — [2610.21893](https://arxiv.org/abs/2610.21893)
- FOCUS: *Training-Free Decision-Preserving Context Compression for LLM Agents* — [2609.37590](https://arxiv.org/abs/2609.37590)
- *Beyond Token Savings: A Systematic Study of Context Compression in LLM Agents* — [2609.32961](https://arxiv.org/abs/2609.32961)
- Coca-Cola: *Tools Need Not Speak in Text: Latent Context Compression for Agents* — [2611.06500](https://arxiv.org/abs/2611.06500)
- ASTC: *In-Model Context Compression with Agentic Soft Tokens for Long-Horizon LLM Agents* — [2610.41291](https://arxiv.org/abs/2610.41291)
- FlexComp: *One Model for Every Ratio in Context Compression* — [2609.11192](https://arxiv.org/abs/2609.11192)
- PACMS: *Submodular Context Selection as a Pluggable Engine for LLM Agents* — [2606.20047](https://arxiv.org/abs/2606.20047)
- *From Long Context to Selective Memory: A Survey of Memory-Centric Compression for LLMs* — [2610.21165](https://arxiv.org/abs/2610.21165)
- *When Summaries Distort Decisions: Information Fidelity in LLM-Compressed Financial Analysis* — [2606.29251](https://arxiv.org/abs/2606.29251)
- *An Empirical Cost Attribution of Context-Compression Gateways in Multi-Turn Coding Agents* — [2609.22114](https://arxiv.org/abs/2609.22114)

**Residual uncertainty:** all sources are 2026 arXiv preprints (several v1); numbers are as reported by authors and not independently reproduced. The DeLoop and CompAct-Bench/GrepMem findings were cross-checked against full-text HTML where cited above; the remaining papers are covered at abstract level. The "958 hits" figure in the task detail reflects the looser web search; the API's strict query yields 128, of which the 40 most recent were screened.
