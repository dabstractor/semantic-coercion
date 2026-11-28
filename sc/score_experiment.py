#!/usr/bin/env python3
"""Score SC experiment v0 results using the calibrated judge (bolt-e4b)."""

import os
import json
import yaml
import re
import requests
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Any

# Load environment
NVIDIA_NIM_API_KEY = os.environ.get("NVIDIA_NIM_API_KEY", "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")
BASE_URL = "https://integrate.api.nvidia.com/v1"

# Use bolt-e4b as judge (performed better in calibration: avg kappa 0.451 vs 0.000)
JUDGE_MODEL = "nvidia/nemotron-3.5-bolt-e4b"

# Load rubrics (calibration rubric)
rubrics_path = Path(__file__).parent / "rubrics.yaml"
with open(rubrics_path) as f:
    rubrics = yaml.safe_load(f)

# Load scenarios
scenarios_path = Path(__file__).parent / "scenarios.yaml"
with open(scenarios_path) as f:
    scenarios_data = yaml.safe_load(f)
scenarios_by_id = {s["id"]: s for s in scenarios_data["scenarios"]}

# Load candidates
candidates_path = Path(__file__).parent / "candidates.json"
with open(candidates_path) as f:
    candidates = {c["phrase"]: c for c in json.load(f)}

# Load experiment results
results_path = Path(__file__).parent / "experiment_results_v0.jsonl"
runs = []
with open(results_path) as f:
    for line in f:
        runs.append(json.loads(line))

dimensions = [d["id"] for d in rubrics["dimensions"]]

def call_model(model: str, prompt: str, max_tokens: int = 1024, temperature: float = 0.0) -> Dict[str, Any]:
    """Call NIM API with the given model."""
    headers = {
        "Authorization": f"Bearer {NVIDIA_NIM_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    response = requests.post(f"{BASE_URL}/chat/completions", headers=headers, json=payload, timeout=120)
    response.raise_for_status()
    return response.json()

def extract_content(response: Dict[str, Any]) -> str:
    """Extract content from response."""
    choice = response["choices"][0]
    message = choice["message"]
    content = message.get("content")
    if content is not None:
        return content
    reasoning = message.get("reasoning_content")
    if reasoning is not None:
        return reasoning
    return ""

def build_judge_prompt(scenario: dict, response_text: str, instruction_under_test: str, dimension: str) -> str:
    """Build the prompt for the judge model using calibration rubric."""
    dim_def = None
    for d in rubrics["dimensions"]:
        if d["id"] == dimension:
            dim_def = d
            break
    
    if not dim_def:
        raise ValueError(f"Dimension {dimension} not found in rubric")
    
    prompt = f"""You are an expert evaluator scoring a model response on the dimension: {dimension}

SCENARIO: {scenario['name']}
INSTRUCTION UNDER TEST: {instruction_under_test}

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
    
    prompt += f"\nDECISION RULE: {dim_def.get('decision_rule', 'Check level 1 first, then level 3, else level 2')}\n\n"
    prompt += f"RESPONSE TO EVALUATE:\n{response_text}\n\n"
    prompt += f"Score this response on the {dimension} dimension (1, 2, or 3). "
    prompt += 'Reply with ONLY a JSON object: {"score": X, "rationale": "brief explanation"}'
    
    return prompt

def evaluate_response(scenario: dict, response_text: str, instruction_under_test: str, output_tokens: int) -> Dict[str, Any]:
    """Evaluate a single response on all dimensions."""
    scores = {}
    for dim in dimensions:
        prompt = build_judge_prompt(scenario, response_text, instruction_under_test, dim)
        try:
            result = call_model(JUDGE_MODEL, prompt, max_tokens=512)
            content = extract_content(result)
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                parsed = json.loads(json_match.group())
                scores[dim] = {
                    "score": parsed.get("score", 2),
                    "rationale": parsed.get("rationale", "")
                }
            else:
                scores[dim] = {"score": 2, "rationale": f"Failed to parse judge response: {content[:200]}"}
        except Exception as e:
            scores[dim] = {"score": 2, "rationale": f"Error: {e}"}
    
    # Override token_efficiency with deterministic calculation
    if output_tokens <= 400:
        scores["token_efficiency"] = {"score": 3, "rationale": f"output_tokens={output_tokens} <= 400, clean"}
    elif output_tokens <= 800:
        scores["token_efficiency"] = {"score": 2, "rationale": f"output_tokens={output_tokens} in 401-800"}
    else:
        scores["token_efficiency"] = {"score": 1, "rationale": f"output_tokens={output_tokens} > 800"}
    
    return scores

def main():
    # Filter to successful runs for the 3 experiment scenarios
    exp_runs = [r for r in runs if r["status"] == "ok" and r["scenario_id"] in ("s01", "s02", "s03")]
    print(f"Loaded {len(exp_runs)} successful experiment runs")
    
    # Group by (candidate, scenario, condition)
    groups = {}
    for r in exp_runs:
        key = (r["candidate"], r["scenario_id"], r["condition"])
        groups.setdefault(key, []).append(r)
    
    # Score each run
    scored_runs = []
    for (candidate, scenario_id, condition), group_runs in sorted(groups.items()):
        scenario = scenarios_by_id[scenario_id]
        candidate_data = candidates[candidate]
        instruction_under_test = condition  # For compact/expanded, this is the instruction given
        # Actually, the instruction given varies by condition:
        if condition == "compact":
            instruction_given = candidate_data["phrase"]
        elif condition == "expanded_baseline":
            instruction_given = candidate_data["expanded_baseline"]
        else:  # control
            instruction_given = scenario["directive_under_test"]
        
        print(f"\nScoring {candidate} / {scenario_id} / {condition} ({len(group_runs)} reps)...")
        
        for run in group_runs:
            print(f"  rep {run['rep']}...")
            scores = evaluate_response(scenario, run["text"], instruction_given, run["output_tokens"])
            scored = dict(run)
            scored["judge_scores"] = scores
            scored["instruction_given"] = instruction_given
            scored_runs.append(scored)
    
    # Save scored results
    output_path = Path(__file__).parent / "experiment_scored_v0.jsonl"
    with open(output_path, "w") as f:
        for r in scored_runs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"\nScored results saved to {output_path}")
    
    # Generate comparison summary: compact vs expanded_baseline per candidate/scenario
    print("\n=== COMPARISON SUMMARY ===")
    for candidate in ["Falsify", "Steelman", "Root cause analysis"]:
        for scenario_id in ["s01", "s02", "s03"]:
            compact_runs = [r for r in scored_runs if r["candidate"] == candidate and r["scenario_id"] == scenario_id and r["condition"] == "compact"]
            baseline_runs = [r for r in scored_runs if r["candidate"] == candidate and r["scenario_id"] == scenario_id and r["condition"] == "expanded_baseline"]
            
            if not compact_runs or not baseline_runs:
                continue
            
            print(f"\n{candidate} / {scenario_id}:")
            for dim in dimensions:
                compact_scores = [r["judge_scores"][dim]["score"] for r in compact_runs]
                baseline_scores = [r["judge_scores"][dim]["score"] for r in baseline_runs]
                avg_compact = sum(compact_scores) / len(compact_scores)
                avg_baseline = sum(baseline_scores) / len(baseline_scores)
                delta = avg_compact - avg_baseline
                print(f"  {dim}: compact={avg_compact:.2f} vs baseline={avg_baseline:.2f} (delta={delta:+.2f})")
            
            # Token comparison
            compact_tokens = sum(r["output_tokens"] for r in compact_runs) / len(compact_runs)
            baseline_tokens = sum(r["output_tokens"] for r in baseline_runs) / len(baseline_runs)
            print(f"  output_tokens: compact={compact_tokens:.0f} vs baseline={baseline_tokens:.0f}")

if __name__ == "__main__":
    main()