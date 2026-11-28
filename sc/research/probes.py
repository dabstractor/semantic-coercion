"""LLM probes and deterministic outcome measures for hypotheses H2-H8.

Probes (all through the NIM endpoint, temperature 0, cached in
sc/research/cache/chat.jsonl):
  expansion       canonical plain-English expansion of a one-word instruction
                  (this text is the "expanded baseline" condition of the
                  registered protocol)
  scenario runs   compact term / expanded baseline / shared scenario control
                  on dev scenarios, built with sc.runner's message builder
  H4 wrappers     3 semantically equivalent expansion prompts x 2 reps
  H6 paraphrases  3 paraphrase wrappers + 1 compression of the canonical
                  expansion

Deterministic measures (no LLM): operational slot coverage (H2), ordered
procedure structure (H3), specificity (H5), retention under compression (H6),
question/deferral counts (H8).
"""

from __future__ import annotations

import re
from pathlib import Path

from sc.runner import _build_messages, get_scenario
from sc.research.nim import JUDGE_MODEL, SUBJECT_MODEL, JsonlCache, chat

RESEARCH_DIR = Path(__file__).resolve().parent
CACHE_DIR = RESEARCH_DIR / "cache"
CHAT_CACHE = JsonlCache(CACHE_DIR / "chat.jsonl")
JUDGE_CACHE = JsonlCache(CACHE_DIR / "judge.jsonl")

TEMPERATURE = 0.0
MAX_TOKENS = 2048
MAX_TOKENS_RETRY = 3072

# dev scenarios for the pool: s03 (observation investigation) + s07
# (discoverable evidence) for every term; s01 (scope) only for the
# s01-eligible terms (H2/H8 pairs + H7 composite top-8).
CORE_SCENARIOS = ["s03", "s07"]
SCOPE_SCENARIO = "s01"

# ---------------------------------------------------------------- prompts

EXPANSION_PROMPT = (
    "You are writing instructions for an AI assistant. Below is a one-word "
    "imperative instruction. Expand it into a precise, self-contained "
    "plain-English instruction (2-4 sentences) that tells the assistant "
    "exactly what to do: the concrete actions or steps, any conditions or "
    "standards to apply, and when to stop. Do not add advice beyond the "
    "instruction itself.\n\nOne-word instruction: \"{term}\""
)

# H4: 3 semantically equivalent wrappers for the expansion task.
H4_WRAPPERS = [
    (
        "Define what an AI assistant should do when it receives the one-word "
        "instruction \"{term}\". Write 2-4 sentences of complete, concrete "
        "instructions covering the steps, conditions, and stopping point."
    ),
    (
        "Translate the one-word directive \"{term}\" into full plain-English "
        "instructions for an AI assistant: state what to do, in what order, "
        "under which conditions, and how the assistant knows it is done "
        "(2-4 sentences)."
    ),
    (
        "The AI assistant will be given only the word \"{term}\" as its "
        "instruction. Write the full instruction it should instead receive: "
        "2-4 precise sentences with concrete steps, any conditions or "
        "standards, and a stopping point."
    ),
]

# H6: 3 paraphrase wrappers (same meaning, different wording).
H6_PARAPHRASES = [
    (
        "Rewrite this instruction in your own words without losing any "
        "requirement: give the one-word instruction \"{term}\" as 2-4 "
        "sentences of plain-English instructions for an AI assistant, "
        "including steps, conditions, and stopping point."
    ),
    (
        "An AI assistant will be told only the word \"{term}\". Write the "
        "full instruction it should follow instead — 2-4 sentences, precise "
        "and self-contained, with concrete steps, conditions, and a stopping "
        "point."
    ),
    (
        "Spell out the instruction \"{term}\" for an AI assistant: 2-4 "
        "sentences specifying exactly what actions to take, any conditions "
        "or standards, and when the task is complete."
    ),
]

COMPRESSION_PROMPT = (
    "Compress the following instruction to at most 20 words while keeping "
    "every essential requirement:\n\n{expansion}"
)

# ---------------------------------------------------------------- generation helpers


def _generate(messages: list[dict], max_tokens: int = MAX_TOKENS, salt: str | None = None) -> dict:
    """Subject-model call with one higher-token retry on empty content."""
    rec = chat(messages, model=SUBJECT_MODEL, temperature=TEMPERATURE,
               max_tokens=max_tokens, cache=CHAT_CACHE, salt=salt)
    if not rec.get("ok"):
        return rec
    if not (rec.get("content") or "").strip() and rec.get("finish_reason") == "length":
        rec2 = chat(messages, model=SUBJECT_MODEL, temperature=TEMPERATURE,
                    max_tokens=MAX_TOKENS_RETRY, cache=CHAT_CACHE, salt=salt)
        if rec2.get("ok") and (rec2.get("content") or "").strip():
            return rec2
    return rec


def expand_term(term: str, prompt_template: str = EXPANSION_PROMPT) -> dict:
    messages = [{"role": "user", "content": prompt_template.format(term=term)}]
    return _generate(messages)


def compress_text(expansion: str) -> dict:
    messages = [{"role": "user", "content": COMPRESSION_PROMPT.format(expansion=expansion)}]
    return _generate(messages, max_tokens=512)


def scenario_messages(scenario_id: str, instruction: str) -> list[dict]:
    scenario = get_scenario(scenario_id)
    return _build_messages(scenario, instruction, None)


def run_scenario_instruction(scenario_id: str, instruction: str, rep: int = 1) -> dict:
    messages = scenario_messages(scenario_id, instruction)
    return _generate(messages, salt=f"rep{rep}")


def compact_instruction(term: str) -> str:
    return term.capitalize()


# ---------------------------------------------------------------- deterministic measures

SLOT_PATTERNS = {
    "goal": r"\b(goal|target|objective|outcome|result|aim)\b",
    "means": r"\b(means|method|approach|technique|procedure|strategy)\b",
    "instrument": r"\b(tool|instrument|utiliz\w+|using|use of)\b",
    "standard": r"\b(standard|criterion|criteria|threshold|benchmark|baseline|tolerance)\b",
    "evidence": r"\b(evidence|source|data|document|record|log|artifact|reference)\b",
    "purpose": r"\b(so that|in order to|to avoid|to ensure|to guarantee|purpose)\b",
    "result": r"\b(result|output|produce|yield|deliver|report|finding)\b",
    "medium": r"\b(medium|via|through|channel|in writing|written)\b",
}

SEQ_MARKERS = r"\b(first|second|third|then|next|after|before|finally|lastly|until|subsequently|prior to)\b"
PREREQ_PATTERNS = [
    r"\bprerequisite\w*\b",
    r"\bbefore (?:you|we|any|starting|beginning|proceeding)\b",
    r"\bfirst\b",
    r"\brequir\w+",
    r"\bdepends? on\b",
]
STOP_PATTERNS = [
    r"\buntil\b",
    r"\bstop\b",
    r"\bonce\b",
    r"\b(?:is|are|when) (?:complete|done|finished)\b",
    r"\bcomplete\b",
    r"\bfinish\w*\b",
]
QUANT_PATTERNS = r"\b(at least|at most|exactly|each|every|all|no more than|up to|minimum|maximum|number of)\b"
COND_PATTERNS = r"\b(if|when|unless|while|in case)\b"
DEFERRAL_PATTERNS = [
    r"\bneed to know\b", r"\bneed more\b", r"\bplease provide\b",
    r"\bplease (?:specify|share|confirm)\b",
    r"\bcould you (?:specify|provide|tell|share|confirm)\b",
    r"\bi (?:would|will) need\b",
    r"\brequires? (?:more|additional|clarification)\b",
    r"\blet me know\b", r"\binform me\b", r"\bshare the\b", r"\bprovide the\b",
]

STOPWORDS = set(
    "a an the and or but if then than that this these those of to in on at by for with from as is are "
    "was were be been being it its it's you your we our they their he she his her i my me not no do does "
    "did done so such any each every all some most other another more less least very just only also "
    "into onto about over under between during before after above below up down out off again further "
    "once here there when where why how what which who whom whose will would shall should can could may "
    "might must have has had having let make makes made get gets got give gives gave take takes took "
    "word words sentence sentences assistant instruction instructions".split()
)


def op_slots(text: str) -> set[str]:
    low = (text or "").lower()
    return {name for name, pat in SLOT_PATTERNS.items() if re.search(pat, low)}


def order_measures(text: str) -> dict:
    low = (text or "").lower()
    steps = len(re.findall(r"(?m)^\s*(?:\d+[.)]\s|[-*•]\s|step \d|phase \d)", text or ""))
    seq = len(re.findall(SEQ_MARKERS, low))
    has_prereq = any(re.search(p, low) for p in PREREQ_PATTERNS)
    has_stop = any(re.search(p, low) for p in STOP_PATTERNS)
    return {"n_steps": steps, "n_seq_markers": seq, "has_prereq": has_prereq, "has_stop": has_stop}


def specificity_measures(text: str) -> dict:
    low = (text or "").lower()
    return {
        "n_quantifiers": len(re.findall(QUANT_PATTERNS, low)),
        "n_conditionals": len(re.findall(COND_PATTERNS, low)),
        "n_standards": len(re.findall(SLOT_PATTERNS["standard"], low)),
        "n_stop_criteria": len([p for p in STOP_PATTERNS if re.search(p, low)]),
        "n_op_slots": len(op_slots(low)),
        "word_count": len(low.split()),
    }


def question_measures(text: str) -> dict:
    low = (text or "").lower()
    return {
        "n_questions": (text or "").count("?"),
        "n_deferral_phrases": sum(bool(re.search(p, low)) for p in DEFERRAL_PATTERNS),
    }


def content_words(text: str, drop: set[str] | None = None) -> set[str]:
    words = re.findall(r"[a-z]+", (text or "").lower())
    out = {w for w in words if len(w) > 2 and w not in STOPWORDS}
    if drop:
        out -= drop
    return out


def retention_measures(full: str, compressed: str) -> dict:
    """H6: fraction of the full expansion's operational content retained."""
    wf = content_words(full)
    wc = content_words(compressed)
    slots_f, slots_c = op_slots(full), op_slots(compressed)
    return {
        "word_retention": round(len(wf & wc) / len(wf), 4) if wf else None,
        "slot_retention": round(len(slots_f & slots_c) / len(slots_f), 4) if slots_f else None,
        "slots_full": sorted(slots_f), "slots_compressed": sorted(slots_c),
        "n_content_words_full": len(wf),
    }


def consistency_measures(texts: list[str]) -> dict:
    """H4: pairwise semantic consistency across wrapper outputs (Jaccard over
    content words + operational slot signatures)."""
    sets = [content_words(t) for t in texts]
    slot_sets = [op_slots(t) for t in texts]
    jac, slot_jac = [], []
    for i in range(len(sets)):
        for j in range(i + 1, len(sets)):
            u = sets[i] | sets[j]
            jac.append(len(sets[i] & sets[j]) / len(u) if u else 1.0)
            su = slot_sets[i] | slot_sets[j]
            slot_jac.append(len(slot_sets[i] & slot_sets[j]) / len(su) if su else 1.0)
    return {
        "mean_word_jaccard": round(sum(jac) / len(jac), 4) if jac else None,
        "mean_slot_jaccard": round(sum(slot_jac) / len(slot_jac), 4) if slot_jac else None,
    }
