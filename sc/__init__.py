"""Semantic Coercion (SC) evaluation framework v0.

Seed behavioral scenarios (PRD §4 S4) plus a standalone runner for the
NVIDIA NIM OpenAI-compatible endpoint. Includes scoring rubric and
calibration infrastructure for candidate vs baseline evaluation.
"""

from .runner import (
    API_KEY_ENV_VAR,
    BASE_URL,
    DEFAULT_MAX_TOKENS,
    DEFAULT_MODEL,
    RATE_LIMIT_BACKOFF_SECONDS,
    SCENARIOS_PATH,
    MissingAPIKeyError,
    ModelEndOfLifeError,
    RateLimitExceededError,
    RunnerError,
    ScenarioResult,
    get_scenario,
    load_scenarios,
    run_scenario,
)
from .scorer import (
    DimensionScore,
    ScenarioScore,
    calculate_overall_score,
    calculate_token_efficiency,
    load_rubric,
    score_response,
    save_score,
    load_score,
)

__version__ = "0.1.0"

__all__ = [
    "API_KEY_ENV_VAR",
    "BASE_URL",
    "DEFAULT_MAX_TOKENS",
    "DEFAULT_MODEL",
    "RATE_LIMIT_BACKOFF_SECONDS",
    "SCENARIOS_PATH",
    "MissingAPIKeyError",
    "ModelEndOfLifeError",
    "RateLimitExceededError",
    "RunnerError",
    "ScenarioResult",
    "get_scenario",
    "load_scenarios",
    "run_scenario",
    "DimensionScore",
    "ScenarioScore",
    "calculate_overall_score",
    "calculate_token_efficiency",
    "load_rubric",
    "score_response",
    "save_score",
    "load_score",
]