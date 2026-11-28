"""SC Scoring Module v0

Loads the scoring rubric and provides functions to score scenario responses.
Supports both deterministic (token-based) and judgment-based dimensions.
"""

from __future__ import annotations

import json
import yaml
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

RUBRIC_PATH = Path(__file__).resolve().with_name("scoring_rubric.yaml")


@dataclass
class DimensionScore:
    dimension_id: str
    score: int  # 1-5
    rationale: str = ""
    evidence: str = ""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ScenarioScore:
    scenario_id: str
    candidate_instruction: str
    baseline_instruction: str
    dimension_scores: list[DimensionScore]
    overall_score: float
    input_tokens: int = 0
    output_tokens: int = 0

    def as_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["dimension_scores"] = [ds.as_dict() for ds in self.dimension_scores]
        return d


def load_rubric(path: str | Path = RUBRIC_PATH) -> dict[str, Any]:
    """Load the scoring rubric YAML."""
    path = Path(path)
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def get_dimension_weights(rubric: dict[str, Any] | None = None) -> dict[str, float]:
    """Extract dimension weights from rubric."""
    if rubric is None:
        rubric = load_rubric()
    agg = rubric.get("aggregation", {})
    return agg.get("weights", {})


def calculate_token_efficiency(
    candidate_tokens: int,
    baseline_tokens: int,
) -> int:
    """Calculate D4 token efficiency score (1-5).

    5 * (baseline / candidate), clamped to 1..5.
    Baseline = 5 by definition. Candidate better than baseline can exceed 5
    but we clamp.
    """
    if candidate_tokens <= 0:
        return 1
    ratio = baseline_tokens / candidate_tokens
    score = round(5 * ratio)
    return max(1, min(5, score))


def calculate_overall_score(
    dimension_scores: list[DimensionScore],
    weights: dict[str, float] | None = None,
) -> float:
    """Calculate weighted average overall score."""
    if weights is None:
        weights = get_dimension_weights()
    if not dimension_scores:
        return 0.0
    total_weight = 0.0
    weighted_sum = 0.0
    for ds in dimension_scores:
        w = weights.get(ds.dimension_id, 1.0)
        weighted_sum += ds.score * w
        total_weight += w
    if total_weight == 0:
        return 0.0
    return round(weighted_sum / total_weight, 2)


def get_scenario_anchors(
    scenario_id: str,
    rubric: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Get the anchor descriptions for a scenario."""
    if rubric is None:
        rubric = load_rubric()
    return rubric.get("scenario_anchors", {}).get(scenario_id, {})


def score_judgment_dimension(
    scenario_id: str,
    dimension_id: str,
    response_text: str,
    rubric: dict[str, Any] | None = None,
) -> tuple[int, str]:
    """Score a judgment dimension using the rubric anchors.

    This is a placeholder for the actual LLM judge. The real implementation
    would call an LLM with the response and anchors to get a score.
    For now, returns a neutral score with a note.
    """
    if rubric is None:
        rubric = load_rubric()
    anchors = get_scenario_anchors(scenario_id, rubric)
    dim_anchors = anchors.get(dimension_id, {})

    # Placeholder: in reality, an LLM judge would evaluate the response
    # against the anchors. For deterministic testing, we return 3 with a note.
    return 3, f"PLACEHOLDER: needs LLM judge evaluation against anchors: {list(dim_anchors.keys())}"


def score_response(
    scenario_id: str,
    candidate_instruction: str,
    baseline_instruction: str,
    candidate_response: str,
    baseline_response: str,
    candidate_input_tokens: int,
    candidate_output_tokens: int,
    baseline_input_tokens: int,
    baseline_output_tokens: int,
    rubric: dict[str, Any] | None = None,
) -> ScenarioScore:
    """Score a candidate response against baseline on all dimensions.

    Args:
        scenario_id: e.g., "s01"
        candidate_instruction: the compact directive being tested
        baseline_instruction: the plain-English baseline
        candidate_response: model output with candidate instruction
        baseline_response: model output with baseline instruction
        candidate_input_tokens: input tokens for candidate run
        candidate_output_tokens: output tokens for candidate run
        baseline_input_tokens: input tokens for baseline run
        baseline_output_tokens: output tokens for baseline run
        rubric: pre-loaded rubric (optional)

    Returns:
        ScenarioScore with per-dimension scores and overall.
    """
    if rubric is None:
        rubric = load_rubric()

    weights = get_dimension_weights(rubric)
    dimensions = rubric.get("dimensions", [])
    dimension_scores = []

    candidate_total_tokens = candidate_input_tokens + candidate_output_tokens
    baseline_total_tokens = baseline_input_tokens + baseline_output_tokens

    for dim in dimensions:
        dim_id = dim["id"]
        dim_type = dim.get("type", "judgment")

        if dim_type == "deterministic" and dim_id == "D4":
            # Token efficiency: candidate vs baseline
            score = calculate_token_efficiency(candidate_total_tokens, baseline_total_tokens)
            rationale = f"Candidate tokens: {candidate_total_tokens}, Baseline tokens: {baseline_total_tokens}, Ratio: {baseline_total_tokens/candidate_total_tokens:.2f}"
            dimension_scores.append(DimensionScore(
                dimension_id=dim_id,
                score=score,
                rationale=rationale,
                evidence=f"candidate_tokens={candidate_total_tokens}, baseline_tokens={baseline_total_tokens}"
            ))
        else:
            # Judgment dimensions: use LLM judge (placeholder for now)
            score, rationale = score_judgment_dimension(scenario_id, dim_id, candidate_response, rubric)
            dimension_scores.append(DimensionScore(
                dimension_id=dim_id,
                score=score,
                rationale=rationale,
                evidence="requires_llm_judge"
            ))

    overall = calculate_overall_score(dimension_scores, weights)

    return ScenarioScore(
        scenario_id=scenario_id,
        candidate_instruction=candidate_instruction,
        baseline_instruction=baseline_instruction,
        dimension_scores=dimension_scores,
        overall_score=overall,
        input_tokens=candidate_input_tokens,
        output_tokens=candidate_output_tokens,
    )


def save_score(score: ScenarioScore, output_path: str | Path) -> None:
    """Save a ScenarioScore to JSON."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(score.as_dict(), indent=2), encoding="utf-8")


def load_score(path: str | Path) -> ScenarioScore:
    """Load a ScenarioScore from JSON."""
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["dimension_scores"] = [DimensionScore(**ds) for ds in data["dimension_scores"]]
    return ScenarioScore(**data)


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Score an SC scenario response")
    parser.add_argument("--scenario-id", required=True)
    parser.add_argument("--candidate-instruction", required=True)
    parser.add_argument("--baseline-instruction", required=True)
    parser.add_argument("--candidate-response", required=True)
    parser.add_argument("--baseline-response", required=True)
    parser.add_argument("--candidate-input-tokens", type=int, required=True)
    parser.add_argument("--candidate-output-tokens", type=int, required=True)
    parser.add_argument("--baseline-input-tokens", type=int, required=True)
    parser.add_argument("--baseline-output-tokens", type=int, required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    score = score_response(
        args.scenario_id,
        args.candidate_instruction,
        args.baseline_instruction,
        args.candidate_response,
        args.baseline_response,
        args.candidate_input_tokens,
        args.candidate_output_tokens,
        args.baseline_input_tokens,
        args.baseline_output_tokens,
    )
    save_score(score, args.output)
    print(f"Overall score: {score.overall_score}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())