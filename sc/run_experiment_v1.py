"""Driver for SC experiment v1: held-back evaluation on s04-s12 with 2 models.

Design (same framework as sc/run_experiment_v0.py, held-back split):
  candidates: "Steelman", "Falsify", "Root cause analysis" (the 3 v0 candidates)
              plus "Adversarial review" (1 new candidate from candidates.json)
  scenarios:  s04-s12 (9 held-back scenarios; v0 used the dev scenarios s01-s03)
  models:     nvidia/nemotron-3.5-lightning-30b-a3b AND
              nvidia/nemotron-3.5-bolt-e4b
  conditions: COMPACT (candidate["phrase"]),
              EXPANDED_BASELINE (candidate["expanded_baseline"]),
              CONTROL (scenario["directive_under_test"])
  reps:       2 per (model, candidate, scenario, condition), temperature 0.0
  total:      2 x 4 x 9 x 3 x 2 = 432 runs

Every run (including failures/nulls) is appended as one JSON line to
sc/experiment_results_v1.jsonl with per-run input/output/reasoning/total
token usage, so token cost is tracked separately per model.

Note on the split: sc/split.json formally lists heldback = s05, s08, s09, s12,
but the v1 task designates the held-back evaluation set as s04-s12 (every
scenario not used by v0's dev runs s01-s03). This driver therefore selects
SCENARIO_IDS explicitly and labels the split "heldback".

Note: max_tokens=2048 (as in v0) so reasoning models leave room for a final
answer; reasoning_content and reasoning_tokens are captured alongside text.

Usage:
    NVIDIA_NIM_API_KEY=... python3 -m sc.run_experiment_v1
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

from sc.runner import RunnerError, load_scenarios, run_scenario

SC_DIR = Path(__file__).resolve().parent
RESULTS_PATH = SC_DIR / "experiment_results_v1.jsonl"
SUMMARY_PATH = SC_DIR / "experiment_summary_v1.md"
CANDIDATES_PATH = SC_DIR / "candidates.json"

SPLIT = "heldback"
SCENARIO_IDS = tuple(f"s{i:02d}" for i in range(4, 13))  # s04..s12
MODELS = (
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "nvidia/nemotron-3.5-bolt-e4b",
)
CANDIDATE_PHRASES = ("Steelman", "Falsify", "Root cause analysis", "Adversarial review")
CONDITIONS = ("compact", "expanded_baseline", "control")
REPS = 2
TEMPERATURE = 0.0
# 2048 (not the 1024 default) so reasoning models leave room for final content.
MAX_TOKENS = 2048
OUTER_RETRY_BACKOFF_SECONDS = 60.0
OUTER_RETRIES = 2  # on top of runner.py's built-in 429 retries (3 x 60s)

TOTAL_RUNS = len(MODELS) * len(CANDIDATE_PHRASES) * len(SCENARIO_IDS) * len(CONDITIONS) * REPS


def load_candidates() -> dict[str, dict]:
    candidates = json.loads(CANDIDATES_PATH.read_text(encoding="utf-8"))
    by_phrase = {c["phrase"]: c for c in candidates}
    missing = [p for p in CANDIDATE_PHRASES if p not in by_phrase]
    if missing:
        raise SystemExit(f"error: candidates not found in {CANDIDATES_PATH}: {missing}")
    return {p: by_phrase[p] for p in CANDIDATE_PHRASES}


def load_heldback_scenarios() -> dict[str, dict]:
    by_id = {s["id"]: s for s in load_scenarios()}
    missing = [s for s in SCENARIO_IDS if s not in by_id]
    if missing:
        raise SystemExit(f"error: scenarios {missing} not found in scenarios.yaml")
    return {s: by_id[s] for s in SCENARIO_IDS}


def condition_instruction(condition: str, candidate: dict, scenario: dict) -> str:
    if condition == "compact":
        return candidate["phrase"]
    if condition == "expanded_baseline":
        return candidate["expanded_baseline"]
    if condition == "control":
        return scenario["directive_under_test"]
    raise ValueError(f"unknown condition {condition!r}")


def model_tag(model: str) -> str:
    return model.rsplit("/", 1)[-1].replace("nemotron-3.5-", "")


def run_one(run_id: str, scenario_id: str, candidate_phrase: str, condition: str,
            rep: int, instruction: str, model: str) -> dict:
    record: dict = {
        "run_id": run_id,
        "line": None,
        "experiment": "sc-experiment-v1",
        "split": SPLIT,
        "scenario_id": scenario_id,
        "candidate": candidate_phrase,
        "condition": condition,
        "rep": rep,
        "instruction": instruction,
        "model": model,
        "temperature": TEMPERATURE,
        "max_tokens": MAX_TOKENS,
        "status": "ok",
        "text": None,
        "reasoning_content": None,
        "input_tokens": None,
        "output_tokens": None,
        "reasoning_tokens": None,
        "total_tokens": None,
        "latency_ms": None,
        "finish_reason": None,
        "retries_used": 0,
        "error": None,
        "judge_scores": None,  # filled later by sc/score_experiment_v1.py
        "started_at": datetime.now(timezone.utc).isoformat(),
        "raw_response": None,
    }
    attempt = 0
    while True:
        try:
            result = run_scenario(
                scenario_id,
                instruction=instruction,
                temperature=TEMPERATURE,
                max_tokens=MAX_TOKENS,
                model=model,
            )
            record.update(
                status="ok",
                text=result.text,
                input_tokens=result.input_tokens,
                output_tokens=result.output_tokens,
                latency_ms=result.latency_ms,
                retries_used=attempt,
                raw_response=result.raw_response,
            )
            usage = result.raw_response.get("usage") or {}
            details = usage.get("completion_tokens_details") or {}
            record["reasoning_tokens"] = details.get("reasoning_tokens")
            record["total_tokens"] = usage.get("total_tokens")
            choice = (result.raw_response.get("choices") or [{}])[0]
            record["finish_reason"] = choice.get("finish_reason")
            message = choice.get("message") or {}
            record["reasoning_content"] = message.get("reasoning_content")
            break
        except RunnerError as exc:
            attempt += 1
            record["retries_used"] = attempt
            if attempt > OUTER_RETRIES:
                record.update(status="error", error=f"{type(exc).__name__}: {exc}")
                break
            print(f"  ! {run_id} attempt {attempt} failed ({type(exc).__name__}); "
                  f"backing off {OUTER_RETRY_BACKOFF_SECONDS}s", flush=True)
            time.sleep(OUTER_RETRY_BACKOFF_SECONDS)
    return record


def main() -> int:
    candidates = load_candidates()
    scenarios = load_heldback_scenarios()
    print(f"split={SPLIT} scenarios={list(scenarios)} models={list(MODELS)} "
          f"candidates={list(candidates)} conditions={list(CONDITIONS)} reps={REPS} "
          f"temperature={TEMPERATURE} max_tokens={MAX_TOKENS} total_runs={TOTAL_RUNS}",
          flush=True)

    # Truncate results file for a fresh, reproducible run.
    RESULTS_PATH.write_text("", encoding="utf-8")

    runs: list[dict] = []
    line_no = 0
    for model in MODELS:
        for phrase in CANDIDATE_PHRASES:
            candidate = candidates[phrase]
            for scenario_id in SCENARIO_IDS:
                scenario = scenarios[scenario_id]
                for condition in CONDITIONS:
                    instruction = condition_instruction(condition, candidate, scenario)
                    for rep in range(1, REPS + 1):
                        run_id = (f"{scenario_id}-{phrase}-{condition}-"
                                  f"{model_tag(model)}-r{rep}")
                        print(f"[{len(runs) + 1}/{TOTAL_RUNS}] {run_id} ...", flush=True)
                        record = run_one(run_id, scenario_id, phrase, condition, rep,
                                         instruction, model)
                        line_no += 1
                        record["line"] = line_no
                        with RESULTS_PATH.open("a", encoding="utf-8") as fh:
                            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
                        runs.append(record)
                        if record["status"] == "ok":
                            print(f"    ok in={record['input_tokens']} "
                                  f"out={record['output_tokens']} "
                                  f"(reasoning={record['reasoning_tokens']}) "
                                  f"lat={record['latency_ms']}ms "
                                  f"text_len={len(record['text'] or '')}", flush=True)
                        else:
                            print(f"    ERROR: {record['error']}", flush=True)

    write_summary(runs, scored=False)
    ok = sum(1 for r in runs if r["status"] == "ok")
    print(f"DONE: {ok}/{len(runs)} runs ok; results -> {RESULTS_PATH}", flush=True)
    return 0 if ok == len(runs) else 1


def _avg(rs, key):
    vals = [r[key] for r in rs if r.get(key) is not None]
    return round(sum(vals) / len(vals), 3) if vals else None


def _score_str(rs) -> str:
    dims = ("instruction_following", "behavioral_fidelity", "token_efficiency",
            "failure_mode_awareness", "reasoning_quality")
    if not any(r.get("judge_scores") for r in rs):
        return "pending_judge"
    parts = []
    for dim in dims:
        vals = [r["judge_scores"][dim]["score"] for r in rs
                if r.get("judge_scores") and dim in r["judge_scores"]]
        parts.append(f"{round(sum(vals) / len(vals), 2)}" if vals else "-")
    return " / ".join(parts)


def write_summary(runs: list[dict], scored: bool) -> None:
    """Write per (model, candidate, scenario, condition) summary tables."""
    groups: dict[tuple, list[dict]] = {}
    for r in runs:
        groups.setdefault(
            (r["model"], r["candidate"], r["scenario_id"], r["condition"]), []
        ).append(r)

    lines = [
        "# SC experiment v1 summary (held-back evaluation)",
        "",
        f"- split: `{SPLIT}` (v1 held-back set s04-s12; v0 dev runs used s01-s03), "
        f"temperature: {TEMPERATURE}, max_tokens: {MAX_TOKENS}, reps: {REPS}",
        f"- models: {', '.join(f'`{m}`' for m in MODELS)}",
        f"- scenarios: {', '.join(SCENARIO_IDS)}; candidates: {', '.join(CANDIDATE_PHRASES)}",
        "- conditions: compact = candidate phrase, expanded_baseline = plain-English "
        "baseline, control = scenario directive_under_test",
        "- raw runs: `experiment_results_v1.jsonl` (one JSON line per run, incl. failed "
        "runs recorded as nulls)",
        "- scored runs: `experiment_scored_v1.jsonl` (judge: "
        "`nvidia/nemotron-3.5-bolt-e4b`, calibrated via agreement-matrix.json)",
        f"- total runs: {len(runs)} "
        f"({sum(1 for r in runs if r['status'] == 'ok')} ok, "
        f"{sum(1 for r in runs if r['status'] != 'ok')} failed/null)",
        "",
    ]

    # Token-cost table per model (separate input/output/reasoning accounting).
    lines += ["## Token costs per model", "",
              "| model | runs | ok | total_input_tokens | total_output_tokens | "
              "total_reasoning_tokens | total_tokens | avg_output_tokens/run |",
              "|---|---|---|---|---|---|---|---|"]
    for model in MODELS:
        rs = [r for r in runs if r["model"] == model]
        ok_rs = [r for r in rs if r["status"] == "ok"]
        lines.append(
            f"| `{model}` | {len(rs)} | {len(ok_rs)} "
            f"| {sum(r['input_tokens'] or 0 for r in ok_rs)} "
            f"| {sum(r['output_tokens'] or 0 for r in ok_rs)} "
            f"| {sum(r['reasoning_tokens'] or 0 for r in ok_rs)} "
            f"| {sum(r['total_tokens'] or 0 for r in ok_rs)} "
            f"| {_avg(ok_rs, 'output_tokens')} |"
        )
    lines += ["",
              "## Per (model, candidate, scenario, condition) detail", ""]

    header = ("| model | candidate | scenario | condition | runs | ok | "
              "avg_input_tokens | avg_output_tokens | avg_reasoning_tokens | "
              "avg_latency_ms | rep_text_identical | behavioral_scores "
              "(instr_follow / behav_fid / token_eff / fail_aware / reasoning) |")
    lines += [header, "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for (model, cand, scen, cond), rs in sorted(groups.items()):
        texts = {r["text"] for r in rs if r["status"] == "ok"}
        identical = "n/a" if len(texts) <= 1 else ("yes" if len(texts) == 1 else "no")
        lines.append(
            f"| {model_tag(model)} | {cand} | {scen} | {cond} | {len(rs)} "
            f"| {sum(1 for r in rs if r['status'] == 'ok')} "
            f"| {_avg(rs, 'input_tokens')} | {_avg(rs, 'output_tokens')} "
            f"| {_avg(rs, 'reasoning_tokens')} | {_avg(rs, 'latency_ms')} "
            f"| {identical} | {_score_str(rs)} |"
        )

    # Compact vs expanded_baseline vs control comparison per model/candidate.
    lines += ["", "## Condition comparison (avg behavioral scores per model x candidate, "
              "over all 9 scenarios x 2 reps)", "",
              "| model | candidate | condition | n | instr_follow | behav_fid | token_eff "
              "| fail_aware | reasoning | avg_output_tokens |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    dims = ("instruction_following", "behavioral_fidelity", "token_efficiency",
            "failure_mode_awareness", "reasoning_quality")
    for model in MODELS:
        for cand in CANDIDATE_PHRASES:
            for cond in CONDITIONS:
                rs = [r for r in runs if r["model"] == model and r["candidate"] == cand
                      and r["condition"] == cond and r.get("judge_scores")]
                if not rs:
                    continue
                cells = []
                for dim in dims:
                    vals = [r["judge_scores"][dim]["score"] for r in rs
                            if dim in r["judge_scores"]]
                    cells.append(round(sum(vals) / len(vals), 2) if vals else None)
                lines.append(
                    f"| {model_tag(model)} | {cand} | {cond} | {len(rs)} "
                    f"| {cells[0]} | {cells[1]} | {cells[2]} | {cells[3]} | {cells[4]} "
                    f"| {_avg(rs, 'output_tokens')} |"
                )

    lines += [
        "",
        "Notes:",
        "- avg_* over successful runs only; failed runs are recorded as nulls in the JSONL.",
        "- rep_text_identical compares the two temperature-0.0 repetitions (determinism check).",
        "- Token costs are tracked per run and aggregated per model above: input / output / "
        "reasoning / total tokens.",
        "- lightning-30b-a3b is a reasoning model (emits reasoning_content; output_tokens "
        "includes reasoning tokens); bolt-e4b returns plain text (reasoning_tokens=0).",
        "- Behavioral scores (1-3 scale) from the bolt-e4b judge on rubrics.yaml dimensions; "
        "token_efficiency is computed deterministically from output_tokens.",
        "",
    ]
    SUMMARY_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"summary -> {SUMMARY_PATH} (scored={scored})", flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
