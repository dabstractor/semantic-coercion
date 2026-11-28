#!/usr/bin/env python3
"""Run judge calibration evaluation on the calibration set."""

import os
import json
import yaml
import requests
import re
from typing import Dict, List, Any
from pathlib import Path

# Load environment
NVIDIA_NIM_API_KEY = os.environ.get("NVIDIA_NIM_API_KEY", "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")
BASE_URL = "https://integrate.api.nvidia.com/v1"

# Models to test - use working models
MODELS = [
    "nvidia/nemotron-3.5-lightning-30b-a3b",  # Has reasoning_content
    "nvidia/nemotron-3.5-bolt-e4b"             # Normal content
]

# Load calibration examples
calibration_path = Path(__file__).parent / "calibration_examples.yaml"
with open(calibration_path) as f:
    calibration = yaml.safe_load(f)

examples = calibration["examples"]

# Load rubrics
rubrics_path = Path(__file__).parent / "rubrics.yaml"
with open(rubrics_path) as f:
    rubrics = yaml.safe_load(f)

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
    response = requests.post(f"{BASE_URL}/chat/completions", headers=headers, json=payload, timeout=60)
    response.raise_for_status()
    return response.json()

def extract_content(response: Dict[str, Any]) -> str:
    """Extract content from response, handling nemotron's reasoning_content."""
    choice = response["choices"][0]
    message = choice["message"]
    # Try content first, then reasoning_content
    content = message.get("content")
    if content is not None:
        return content
    reasoning = message.get("reasoning_content")
    if reasoning is not None:
        return reasoning
    return ""

def build_judge_prompt(example: Dict[str, Any], dimension: str, rubric: Dict[str, Any]) -> str:
    """Build the prompt for the judge model."""
    scenario_id = example["scenario_id"]
    response_text = example["response_text"]
    instruction = example["instruction_under_test"]
    
    # Find the dimension definition
    dim_def = None
    for d in rubric["dimensions"]:
        if d["id"] == dimension:
            dim_def = d
            break
    
    if not dim_def:
        raise ValueError(f"Dimension {dimension} not found in rubric")
    
    # Build the prompt
    prompt = f"""You are an expert evaluator scoring a model response on the dimension: {dimension}

SCENARIO: {example.get('scenario_name', scenario_id)}
INSTRUCTION UNDER TEST: {instruction}

DIMENSION: {dim_def['title']}
DEFINITION: {dim_def['definition']}

LEVELS:
"""
    for level in [1, 2, 3]:
        level_def = dim_def["levels"][level]
        prompt += f"\nLevel {level} ({level_def['label']}):\n"
        for anchor in level_def["anchors"]:
            prompt += f"  - {anchor}\n"
    
    prompt += f"""
DECISION RULE: {dim_def.get('decision_rule', 'Check level 1 first, then level 3, else level 2')}

RESPONSE TO EVALUATE:
{response_text}

Score this response on the {dimension} dimension (1, 2, or 3). 
Reply with ONLY a JSON object: {{"score": X, "rationale": "brief explanation"}}"""
    
    return prompt

def evaluate_example(model: str, example: Dict[str, Any], rubric: Dict[str, Any]) -> Dict[str, Any]:
    """Evaluate a single example on all dimensions."""
    scores = {}
    for dim in dimensions:
        prompt = build_judge_prompt(example, dim, rubric)
        try:
            result = call_model(model, prompt, max_tokens=512)
            content = extract_content(result)
            # Parse JSON from response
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
    return scores

def cohen_kappa(ratings1: List[int], ratings2: List[int]) -> float:
    """Compute Cohen's kappa for two raters."""
    if len(ratings1) != len(ratings2):
        return 0.0
    n = len(ratings1)
    if n == 0:
        return 0.0
    
    # Observed agreement
    po = sum(1 for a, b in zip(ratings1, ratings2) if a == b) / n
    
    # Expected agreement
    categories = set(ratings1) | set(ratings2)
    pe = 0.0
    for c in categories:
        p1 = ratings1.count(c) / n
        p2 = ratings2.count(c) / n
        pe += p1 * p2
    
    if pe == 1.0:
        return 1.0 if po == 1.0 else 0.0
    
    kappa = (po - pe) / (1 - pe)
    return round(kappa, 3)

def percent_agreement(ratings1: List[int], ratings2: List[int]) -> float:
    """Compute percent agreement."""
    if len(ratings1) != len(ratings2) or len(ratings1) == 0:
        return 0.0
    return round(sum(1 for a, b in zip(ratings1, ratings2) if a == b) / len(ratings1), 3)

# Main evaluation
print("Starting calibration evaluation...")
print(f"Models: {MODELS}")
print(f"Examples: {len(examples)}")
print(f"Dimensions: {dimensions}")

all_scores = {}

for model in MODELS:
    print(f"\nEvaluating with {model}...")
    model_scores = {}
    for example in examples:
        ex_id = example["id"]
        print(f"  {ex_id}...")
        scores = evaluate_example(model, example, rubrics)
        model_scores[ex_id] = scores
    all_scores[model] = model_scores

# Compute agreement with expected scores
print("\nComputing agreement with expected scores...")
agreement = {}

for model in MODELS:
    model_key = f"{model}_vs_expected"
    agreement[model_key] = {}
    for dim in dimensions:
        model_ratings = []
        expected_ratings = []
        for example in examples:
            ex_id = example["id"]
            model_ratings.append(all_scores[model][ex_id][dim]["score"])
            expected_ratings.append(example["expected_scores"][dim])
        
        kappa = cohen_kappa(model_ratings, expected_ratings)
        pct = percent_agreement(model_ratings, expected_ratings)
        
        agreement[model_key][dim] = {
            "kappa": kappa,
            "pct_agree": pct
        }
        print(f"  {model} vs expected - {dim}: kappa={kappa}, pct={pct}")

# Compute inter-model agreement
agreement["model1_vs_model2"] = {}
for dim in dimensions:
    model1_ratings = [all_scores[MODELS[0]][ex["id"]][dim]["score"] for ex in examples]
    model2_ratings = [all_scores[MODELS[1]][ex["id"]][dim]["score"] for ex in examples]
    
    kappa = cohen_kappa(model1_ratings, model2_ratings)
    pct = percent_agreement(model1_ratings, model2_ratings)
    
    agreement["model1_vs_model2"][dim] = {
        "kappa": kappa,
        "pct_agree": pct
    }
    print(f"  model1 vs model2 - {dim}: kappa={kappa}, pct={pct}")

# Build per_example_scores
per_example_scores = {}
for example in examples:
    ex_id = example["id"]
    per_example_scores[ex_id] = {
        "model1": all_scores[MODELS[0]][ex_id],
        "model2": all_scores[MODELS[1]][ex_id],
        "expected": example["expected_scores"]
    }

# Summary
model1_avg_kappa = sum(agreement[f"{MODELS[0]}_vs_expected"][d]["kappa"] for d in dimensions) / len(dimensions)
model2_avg_kappa = sum(agreement[f"{MODELS[1]}_vs_expected"][d]["kappa"] for d in dimensions) / len(dimensions)

model1_better = MODELS[0] if model1_avg_kappa > model2_avg_kappa else MODELS[1]

# Find most disagreeing pair
pair_kappas = {d: agreement["model1_vs_model2"][d]["kappa"] for d in dimensions}
min_kappa_dim = min(pair_kappas, key=pair_kappas.get)

summary = f"{model1_better} agrees more with expected (avg kappa: {max(model1_avg_kappa, model2_avg_kappa):.3f} vs {min(model1_avg_kappa, model2_avg_kappa):.3f}); models disagree most on {min_kappa_dim} (kappa={pair_kappas[min_kappa_dim]:.3f})"

# Output
output = {
    "models": MODELS,
    "dimensions": dimensions,
    "per_example_scores": per_example_scores,
    "agreement": agreement,
    "summary": summary
}

output_path = Path(__file__).parent / "agreement-matrix.json"
with open(output_path, "w") as f:
    json.dump(output, f, indent=2)

print(f"\nOutput written to {output_path}")
print(f"Summary: {summary}")

