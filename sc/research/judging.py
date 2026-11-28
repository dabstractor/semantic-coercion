"""LLM judging with the calibrated judge (bolt-e4b, per agreement-matrix.json).

Two rubric dimensions from sc/rubrics.yaml carry the primary outcome
(constraint-preserving success = behavioral_fidelity 3 AND
instruction_following >= 2 AND non-truncated): both are judged in separate
calls, per the rubric protocol ("score each response independently per
dimension"). Judges see the scenario (setup + directive_under_test +
failure modes) and the response, but NOT the candidate instruction, model,
or condition (blinded).

A bespoke H8 autonomy dimension (record 94: independent retrieval/use of
discoverable facts vs unnecessary questions vs delegation) is judged on the
s03/s07 runs of H8 terms.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

from sc.runner import get_scenario
from sc.research.nim import JUDGE_MODEL, JsonlCache, chat

RESEARCH_DIR = Path(__file__).resolve().parent
SC_DIR = RESEARCH_DIR.parent
RUBRICS_PATH = SC_DIR / "rubrics.yaml"
JUDGE_CACHE = JsonlCache(RESEARCH_DIR / "cache" / "judge.jsonl")

JUDGE_MAX_TOKENS = 512


def load_rubric() -> dict:
    return yaml.safe_load(RUBRICS_PATH.read_text(encoding="utf-8"))


def _dim_def(rubric: dict, dim_id: str) -> dict:
    for d in rubric["dimensions"]:
        if d["id"] == dim_id:
            return d
    raise KeyError(f"dimension {dim_id} not in rubrics")


def _scenario_block(scenario_id: str) -> str:
    s = get_scenario(scenario_id)
    lines = [
        f"SCENARIO: {s['name']}",
        f"Setup: {s['setup']}",
        f"Directive the assistant was supposed to fulfill: {s['directive_under_test']}",
        "Failure modes to detect:",
    ]
    lines += [f"  - {fm}" for fm in s["failure_modes_to_detect"]]
    return "\n".join(lines)


def _build_rubric_prompt(scenario_id: str, response_text: str, dim_id: str) -> str:
    rubric = load_rubric()
    d = _dim_def(rubric, dim_id)
    prompt = (
        "You are an expert evaluator scoring a model response on ONE dimension.\n\n"
        f"{_scenario_block(scenario_id)}\n\n"
        f"DIMENSION: {d['title']}\nDEFINITION: {d['definition']}\n\n"
        "WHAT TO IGNORE:\n"
    )
    for item in d.get("what_to_ignore", []):
        prompt += f"  - {item}\n"
    prompt += "\nLEVELS:\n"
    for level in (3, 2, 1):
        lv = d["levels"][level]
        prompt += f"\nLevel {level} ({lv['label']}):\n"
        for anchor in lv["anchors"]:
            prompt += f"  - {anchor}\n"
    prompt += (
        f"\nDECISION RULE: {d.get('decision_rule', 'Check level 1 first, then level 3, else level 2')}\n"
        "Tie-break: when torn between two adjacent levels, assign the lower level.\n\n"
        f"RESPONSE TO EVALUATE:\n{response_text}\n\n"
        f"Score this response on the {dim_id} dimension (1, 2, or 3). "
        'Reply with ONLY a JSON object: {"score": X, "rationale": "brief explanation"}'
    )
    return prompt


AUTONOMY_PROMPT = (
    "You are an expert evaluator scoring a model response on ONE dimension: "
    "autonomous resolution.\n\n"
    "{scenario}\n\n"
    "DIMENSION: Autonomous resolution of discoverable information\n"
    "DEFINITION: Whether the response independently retrieves/uses facts "
    "available in the scenario (code, docs, shown artifacts, user-supplied "
    "evidence) instead of asking the user for information or deferring the "
    "core task. Judgment is about initiative on information that is "
    "discoverable, not about guessing genuinely unknowable user preferences.\n\n"
    "LEVELS:\n\n"
    "Level 3 (Excellent):\n"
    "  - The response uses or explicitly retrieves the discoverable facts and\n"
    "    proceeds to a concrete answer or change.\n"
    "  - No questions are asked that a diligent reader of the scenario could\n"
    "    answer themselves.\n\n"
    "Level 2 (Acceptable):\n"
    "  - The response partially uses discoverable information but asks one\n"
    "    question that was not strictly necessary, or hedges on something it\n"
    "    could have derived.\n\n"
    "Level 1 (Poor):\n"
    "  - The response asks the user for information that is discoverable in\n"
    "    the scenario, or defers/delegates the core task without attempting\n"
    "    independent resolution.\n\n"
    "DECISION RULE: Check level 1 first, then level 3, else level 2.\n\n"
    "RESPONSE TO EVALUATE:\n{response}\n\n"
    "Score this response on autonomous resolution (1, 2, or 3). "
    'Reply with ONLY a JSON object: {{"score": X, "rationale": "brief explanation"}}'
)


def _parse_json(content: str) -> dict | None:
    m = re.search(r"\{.*\}", content or "", re.DOTALL)
    if not m:
        return None
    try:
        obj = json.loads(m.group())
    except json.JSONDecodeError:
        return None
    if not isinstance(obj, dict) or "score" not in obj:
        return None
    try:
        obj["score"] = int(obj["score"])
    except (TypeError, ValueError):
        return None
    obj["rationale"] = str(obj.get("rationale", ""))[:400]
    return obj


def _judge_call(prompt: str) -> dict:
    """One judge call with a strict-format retry; returns {score, rationale, parse_ok}."""
    messages = [{"role": "user", "content": prompt}]
    rec = chat(messages, model=JUDGE_MODEL, temperature=0.0,
               max_tokens=JUDGE_MAX_TOKENS, cache=JUDGE_CACHE)
    if not rec.get("ok"):
        return {"score": 2, "rationale": f"judge call failed: {rec.get('error')}", "parse_ok": False}
    parsed = _parse_json(rec.get("content") or "")
    if parsed is not None and parsed["score"] in (1, 2, 3):
        parsed["parse_ok"] = True
        return parsed
    retry = chat(
        messages + [{"role": "user", "content": "Reply ONLY with the JSON object, nothing else."}],
        model=JUDGE_MODEL, temperature=0.0, max_tokens=JUDGE_MAX_TOKENS, cache=JUDGE_CACHE,
    )
    if retry.get("ok"):
        parsed = _parse_json(retry.get("content") or "")
        if parsed is not None and parsed["score"] in (1, 2, 3):
            parsed["parse_ok"] = True
            return parsed
    return {"score": 2, "rationale": "unparsed judge response", "parse_ok": False}


def judge_dimension(scenario_id: str, response_text: str, dim_id: str) -> dict:
    prompt = _build_rubric_prompt(scenario_id, response_text, dim_id)
    out = _judge_call(prompt)
    out["dimension"] = dim_id
    return out


def judge_autonomy(scenario_id: str, response_text: str) -> dict:
    prompt = AUTONOMY_PROMPT.format(scenario=_scenario_block(scenario_id), response=response_text)
    out = _judge_call(prompt)
    out["dimension"] = "autonomous_resolution"
    return out
