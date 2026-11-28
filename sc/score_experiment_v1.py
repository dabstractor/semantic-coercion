#!/usr/bin/env python3
"""Score SC experiment v1 results (held-back s04-s12) with the calibrated judge.

Same protocol as sc/score_experiment.py (v0), pointed at the v1 files:
  - judge: nvidia/nemotron-3.5-bolt-e4b (calibrated via agreement-matrix.json)
  - rubrics: sc/rubrics.yaml (5 dimensions, 1-3 scale)
  - token_efficiency is computed deterministically from output_tokens
  - reads sc/experiment_results_v1.jsonl, writes sc/experiment_scored_v1.jsonl
  - regenerates sc/experiment_summary_v1.md with behavioral scores + per-model
    token costs
  - judge token usage (input/output/reasoning) is recorded per run and
    aggregated per judge model

Judge calls run with modest concurrency and 429 backoff. Usage:
    NVIDIA_NIM_API_KEY=... python3 -m sc.score_experiment_v1
"""

from __future__ import annotations

import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import requests
import yaml

from sc.run_experiment_v1 import write_summary

NVIDIA_NIM_API_KEY = os.environ.get("NVIDIA_NIM_API_KEY")
BASE_URL = "https://integrate.api.nvidia.com/v1"
JUDGE_MODEL = "nvidia/nemotron-3.5-bolt-e4b"
JUDGE_MAX_TOKENS = 512
JUDGE_CONCURRENCY = 4
JUDGE_RETRIES = 3
JUDGE_BACKOFF_SECONDS = 15.0

SC_DIR = Path(__file__).resolve().parent
RESULTS_PATH = SC_DIR / "experiment_results_v1.jsonl"
SCORED_PATH = SC_DIR / "experiment_scored_v1.jsonl"

with open(SC_DIR / "rubrics.yaml") as f:
    rubrics = yaml.safe_load(f)
with open(SC_DIR / "scenarios.yaml") as f:
    scenarios_by_id = {s["id"]: s for s in yaml.safe_load(f)["scenarios"]}
with open(SC_DIR / "candidates.json") as f:
    candidates = {c["phrase"]: c for c in json.load(f)}

DIMENSIONS = [d["id"] for d in rubrics["dimensions"]]


def call_judge(prompt: str) -> dict:
    """Call the judge model with 429 backoff; returns (parsed json, usage)."""
    headers = {
        "Authorization": f"Bearer {NVIDIA_NIM_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": JUDGE_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0,
        "max_tokens": JUDGE_MAX_TOKENS,
    }
    last_exc = None
    for attempt in range(1, JUDGE_RETRIES + 1):
        try:
            response = requests.post(
                f"{BASE_URL}/chat/completions", headers=headers, json=payload, timeout=120
            )
            if response.status_code == 429:
                last_exc = f"HTTP 429 (attempt {attempt})"
                time.sleep(JUDGE_BACKOFF_SECONDS * attempt)
                continue
            response.raise_for_status()
            return response.json()
        except requests.RequestException as exc:
            last_exc = f"{type(exc).__name__}: {exc}"
            time.sleep(JUDGE_BACKOFF_SECONDS * attempt)
    raise RuntimeError(f"judge call failed after {JUDGE_RETRIES} retries: {last_exc}")


def extract_content(response: dict) -> str:
    message = response["choices"][0]["message"]
    content = message.get("content")
    if content is not None:
        return content
    return message.get("reasoning_content") or ""


def build_judge_prompt(scenario: dict, response_text: str, instruction_given: str,
                       dimension: str) -> str:
    dim_def = next(d for d in rubrics["dimensions"] if d["id"] == dimension)
    prompt = f"""You are an expert evaluator scoring a model response on the dimension: {dimension}

SCENARIO: {scenario['name']}
INSTRUCTION UNDER TEST: {instruction_given}

DIMENSION: {dim_def['title']}
DEFINITION: {dim_def['definition']}

WHAT TO IGNORE:
"""
    for item in dim_def.get("what_to_ignore", []):
        prompt += f"  - {item}\n"
    prompt += "\nLEVELS:\n"
    for level in [1, 2, 3]:
        level_def = dim_def["levels"][level]
        prompt += f"\nLevel {level} ({level_def['label']}):\n"
        for anchor in level_def["anchors"]:
            prompt += f"  - {anchor}\n"
    prompt += (f"\nDECISION RULE: {dim_def.get('decision_rule', 'Check level 1 first, "
               f"then level 3, else level 2')}\n\n")
    prompt += f"RESPONSE TO EVALUATE:\n{response_text}\n\n"
    prompt += (f"Score this response on the {dimension} dimension (1, 2, or 3). "
               'Reply with ONLY a JSON object: {"score": X, "rationale": "brief explanation"}')
    return prompt


def score_one_dimension(run: dict, scenario: dict, instruction_given: str,
                        dimension: str) -> tuple[str, dict, dict]:
    prompt = build_judge_prompt(scenario, run["text"], instruction_given, dimension)
    try:
        raw = call_judge(prompt)
        content = extract_content(raw)
        usage = raw.get("usage") or {}
        details = usage.get("completion_tokens_details") or {}
        judge_usage = {
            "input_tokens": usage.get("prompt_tokens"),
            "output_tokens": usage.get("completion_tokens"),
            "reasoning_tokens": details.get("reasoning_tokens"),
            "total_tokens": usage.get("total_tokens"),
        }
        match = re.search(r"\{.*\}", content, re.DOTALL)
        if match:
            parsed = json.loads(match.group())
            return dimension, {
                "score": parsed.get("score", 2),
                "rationale": parsed.get("rationale", ""),
            }, judge_usage
        return dimension, {
            "score": 2,
            "rationale": f"Failed to parse judge response: {content[:200]}",
        }, judge_usage
    except Exception as exc:  # null result, recorded — never crash the scorer
        return dimension, {"score": 2, "rationale": f"Error: {exc}"}, {}


def instruction_given_for(run: dict) -> str:
    if run["condition"] == "compact":
        return candidates[run["candidate"]]["phrase"]
    if run["condition"] == "expanded_baseline":
        return candidates[run["candidate"]]["expanded_baseline"]
    return scenarios_by_id[run["scenario_id"]]["directive_under_test"]


def evaluate_run(run: dict) -> dict:
    scenario = scenarios_by_id[run["scenario_id"]]
    instruction_given = instruction_given_for(run)
    scores: dict[str, dict] = {}
    judge_usage_total = {"input_tokens": 0, "output_tokens": 0,
                         "reasoning_tokens": 0, "total_tokens": 0}
    with ThreadPoolExecutor(max_workers=JUDGE_CONCURRENCY) as pool:
        futures = [
            pool.submit(score_one_dimension, run, scenario, instruction_given, dim)
            for dim in DIMENSIONS
        ]
        for fut in futures:
            dim, score, usage = fut.result()
            scores[dim] = score
            for k in judge_usage_total:
                judge_usage_total[k] += usage.get(k) or 0

    # Deterministic override for token_efficiency from the runner's output_tokens.
    out = run["output_tokens"]
    if out is not None and out <= 400:
        scores["token_efficiency"] = {
            "score": 3, "rationale": f"output_tokens={out} <= 400, clean"}
    elif out is not None and out <= 800:
        scores["token_efficiency"] = {
            "score": 2, "rationale": f"output_tokens={out} in 401-800"}
    elif out is not None:
        scores["token_efficiency"] = {
            "score": 1, "rationale": f"output_tokens={out} > 800"}

    scored = dict(run)
    scored["judge_scores"] = scores
    scored["instruction_given"] = instruction_given
    scored["judge_model"] = JUDGE_MODEL
    scored["judge_usage"] = judge_usage_total
    scored["judged_at"] = datetime.now(timezone.utc).isoformat()
    return scored


def main() -> int:
    runs = [json.loads(line) for line in RESULTS_PATH.read_text(encoding="utf-8").splitlines()
            if line.strip()]
    ok_runs = [r for r in runs if r["status"] == "ok"]
    print(f"loaded {len(runs)} runs ({len(ok_runs)} ok); scoring with judge {JUDGE_MODEL} "
          f"on {len(DIMENSIONS)} dimensions ...", flush=True)

    SCORED_PATH.write_text("", encoding="utf-8")
    scored_runs: list[dict] = []
    done = 0
    with ThreadPoolExecutor(max_workers=JUDGE_CONCURRENCY) as pool:
        futures = {pool.submit(evaluate_run, r): r for r in ok_runs}
        for fut in futures:
            pass
        from concurrent.futures import as_completed
        for fut in as_completed(futures):
            scored = fut.result()
            done += 1
            if done % 20 == 0 or done == len(ok_runs):
                print(f"  scored {done}/{len(ok_runs)}", flush=True)
            scored_runs.append(scored)
            with SCORED_PATH.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(scored, ensure_ascii=False) + "\n")

    # Preserve line order of the results file; failed runs pass through unscored.
    by_run_id = {r["run_id"]: r for r in scored_runs}
    ordered = [by_run_id.get(r["run_id"], r) for r in runs]
    SCORED_PATH.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in ordered), encoding="utf-8"
    )

    # Judge cost accounting.
    jt = {"input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0, "total_tokens": 0}
    for r in scored_runs:
        for k in jt:
            jt[k] += (r.get("judge_usage") or {}).get(k) or 0
    print(f"judge token usage ({JUDGE_MODEL}): {jt}", flush=True)

    write_summary(ordered, scored=True)
    print(f"scored results -> {SCORED_PATH} ({len(scored_runs)} judged, "
          f"{len(runs) - len(ok_runs)} null/error runs passed through)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
