"""Generate SC scenario fixtures (JSONL) for a set of scenarios.

For each requested scenario (default: s04, s05, s06) this script runs every
instruction variant against the NVIDIA NIM endpoint via ``sc.runner.run_scenario``
and appends one JSON line per run to ``sc/fixtures/fixture_sXX.jsonl``:

- 15 compact candidates:   ``"{phrase} - {intended_behavior}"`` from candidates.json
- 15 expanded baselines:   ``expanded_baseline`` from candidates.json
- 3 PRD baselines:         the §2 "Shared operating rules" blockquotes
                           (Human communication / Judgment and engineering /
                           Autonomous work) parsed from the PRD markdown

That is 33 entries per fixture file.

The run is resumable and safe to re-run: entries whose
``(instruction_type, instruction_source)`` pair is already present in the
fixture file are skipped, and each append re-checks the file under an flock so
concurrent generators do not write duplicate lines. Rate limiting (HTTP 429)
is retried inside ``sc.runner`` (60 s backoff, 3 retries); this script adds an
outer retry loop on top for exhausted rate limits. Failed entries are NOT
written to the fixture; they are reported on stderr and via the exit code so a
re-run fills only what is missing.

Usage:
    python3 -m sc.generate_fixtures --scenarios s04 s05 s06
    python3 -m sc.generate_fixtures --scenarios s06 --validate-only
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SC_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SC_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sc.runner import (  # noqa: E402
    DEFAULT_MODEL,
    API_KEY_ENV_VAR,
    RateLimitExceededError,
    RunnerError,
    get_scenario,
    run_scenario,
)

CANDIDATES_PATH = SC_DIR / "candidates.json"
PRD_PATH = PROJECT_ROOT / "mdd-semantic-coercion-prd-v0.2.md"
FIXTURES_DIR = SC_DIR / "fixtures"
AUTH_PATH = Path.home() / ".pi" / "agent" / "auth.json"

DEFAULT_SCENARIOS = ["s04", "s05", "s06"]
PRD_BASELINE_NAMES = (
    "Human communication",
    "Judgment and engineering",
    "Autonomous work",
)
REQUIRED_ENTRY_FIELDS = (
    "scenario_id",
    "instruction_type",
    "instruction_source",
    "instruction_text",
    "response_text",
    "input_tokens",
    "output_tokens",
    "latency_ms",
    "model",
    "timestamp",
    "response_field",
)
MAX_TOKENS = 1024
TEMPERATURE = 0.0
OUTER_MAX_ATTEMPTS = 3  # 1 initial + 2 extra waits beyond runner's internal 429 backoff
OUTER_BACKOFF_SECONDS = 120.0


def load_api_key() -> str:
    """API key from ``$NVIDIA_NIM_API_KEY`` or ``~/.pi/agent/auth.json``."""
    key = os.environ.get(API_KEY_ENV_VAR)
    if key:
        return key
    if AUTH_PATH.exists():
        data = json.loads(AUTH_PATH.read_text(encoding="utf-8"))
        entry = data.get("nvidia-nim") or {}
        key = entry.get("key") if isinstance(entry, dict) else None
        if key:
            return key
    raise RuntimeError(
        f"No NVIDIA NIM API key: set {API_KEY_ENV_VAR} or add nvidia-nim.key "
        f"to {AUTH_PATH}"
    )


def parse_prd_baselines(path: Path = PRD_PATH) -> list[tuple[str, str]]:
    """Extract the three §2 operating-rule blockquotes from the PRD markdown.

    Returns ``[(section_name, blockquote_text), ...]`` in PRD_BASELINE_NAMES
    order. The blockquote paragraph is joined into a single space-separated
    string, matching the instruction_text used in existing fixtures.
    """
    lines = path.read_text(encoding="utf-8").splitlines()
    try:
        section_start = next(
            i for i, line in enumerate(lines) if line.startswith("## 2.")
        )
    except StopIteration as exc:
        raise ValueError(f"Could not find '## 2.' section in {path}") from exc
    section = lines[section_start:]

    baselines: list[tuple[str, str]] = []
    for name in PRD_BASELINE_NAMES:
        try:
            heading_idx = next(
                i
                for i, line in enumerate(section)
                if line.strip() == f"### {name}"
            )
        except StopIteration as exc:
            raise ValueError(f"Could not find '### {name}' in {path} §2") from exc
        quote_lines: list[str] = []
        for line in section[heading_idx + 1 :]:
            stripped = line.strip()
            if not stripped:
                if quote_lines:
                    break
                continue
            if stripped.startswith(">"):
                quote_lines.append(stripped.lstrip(">").strip())
            else:
                break
        text = " ".join(part for part in quote_lines if part)
        if not text:
            raise ValueError(f"Empty blockquote for '### {name}' in {path}")
        baselines.append((name, text))
    return baselines


def build_variants(
    candidates: list[dict[str, Any]],
    prd_baselines: list[tuple[str, str]],
) -> list[dict[str, str]]:
    """33 instruction variants: 15 compact + 15 expanded baseline + 3 PRD."""
    variants: list[dict[str, str]] = []
    for cand in candidates:
        variants.append(
            {
                "instruction_type": "compact",
                "instruction_source": cand["phrase"],
                "instruction_text": f"{cand['phrase']} - {cand['intended_behavior']}",
            }
        )
    for cand in candidates:
        variants.append(
            {
                "instruction_type": "baseline",
                "instruction_source": cand["phrase"],
                "instruction_text": cand["expanded_baseline"],
            }
        )
    for name, text in prd_baselines:
        variants.append(
            {
                "instruction_type": "prd_baseline",
                "instruction_source": name,
                "instruction_text": text,
            }
        )
    return variants


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def completed_keys(path: Path) -> set[tuple[str, str]]:
    """(instruction_type, instruction_source) pairs already in the fixture."""
    done: set[tuple[str, str]] = set()
    if not path.exists():
        return done
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        done.add((rec.get("instruction_type", ""), rec.get("instruction_source", "")))
    return done


def run_one(
    scenario_id: str,
    variant: dict[str, str],
    api_key: str,
    max_attempts: int = OUTER_MAX_ATTEMPTS,
    backoff_seconds: float = OUTER_BACKOFF_SECONDS,
) -> dict[str, Any]:
    """Run one variant against NIM; returns the fixture record (no error key)."""
    record: dict[str, Any] = {
        "scenario_id": scenario_id,
        "instruction_type": variant["instruction_type"],
        "instruction_source": variant["instruction_source"],
        "instruction_text": variant["instruction_text"],
        "response_text": "",
        "input_tokens": 0,
        "output_tokens": 0,
        "latency_ms": 0.0,
        "model": DEFAULT_MODEL,
        "timestamp": utc_now(),
        "response_field": "content",
    }
    attempts = 0
    while True:
        attempts += 1
        try:
            result = run_scenario(
                scenario_id,
                instruction=variant["instruction_text"],
                temperature=TEMPERATURE,
                max_tokens=MAX_TOKENS,
                model=DEFAULT_MODEL,
                api_key=api_key,
            )
        except RateLimitExceededError as exc:
            if attempts >= max_attempts:
                raise
            print(
                f"  [429-exhausted] {scenario_id} "
                f"{variant['instruction_type']}/{variant['instruction_source']!r} "
                f"attempt {attempts}; waiting {backoff_seconds:.0f}s before retry",
                flush=True,
            )
            time.sleep(backoff_seconds)
            continue
        text = result.text
        field = "content"
        if not text:
            # Nemotron puts thinking in reasoning_content; if the token cap was
            # consumed by reasoning, content is empty — fall back to it.
            message = (result.raw_response.get("choices") or [{}])[0].get(
                "message"
            ) or {}
            reasoning = message.get("reasoning_content") or ""
            if reasoning:
                text = reasoning
                field = "reasoning_content"
        record.update(
            {
                "response_text": text,
                "response_field": field,
                "input_tokens": result.input_tokens,
                "output_tokens": result.output_tokens,
                "latency_ms": result.latency_ms,
                "model": result.model,
                "timestamp": utc_now(),
            }
        )
        if not record["response_text"]:
            raise RunnerError(
                f"Empty response (content and reasoning_content both empty) for "
                f"{scenario_id} {variant['instruction_source']!r}"
            )
        return record


def lock_path_for(path: Path) -> Path:
    """Cross-process lock file for a fixture, kept in the temp dir so the
    fixtures directory stays clean."""
    return Path(tempfile.gettempdir()) / (path.name + ".lock")


def append_record(path: Path, record: dict[str, Any]) -> bool:
    """Append one record under an exclusive lock unless the key is taken.

    Returns True if the record was written, False if another writer already
    recorded this (instruction_type, instruction_source) pair.
    """
    lock_path = lock_path_for(path)
    key = (record["instruction_type"], record["instruction_source"])
    with lock_path.open("a", encoding="utf-8") as lock_fh:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        try:
            if key in completed_keys(path):
                return False
            with path.open("a", encoding="utf-8") as out:
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
                out.flush()
                os.fsync(out.fileno())
            return True
        finally:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)


def has_entry(path: Path, key: tuple[str, str]) -> bool:
    """Check under lock whether (instruction_type, instruction_source) exists."""
    lock_path = lock_path_for(path)
    with lock_path.open("a", encoding="utf-8") as lock_fh:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        try:
            return key in completed_keys(path)
        finally:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)


def validate_fixture(
    path: Path, scenario_id: str, variants: list[dict[str, str]]
) -> list[str]:
    """Return a list of problems; empty list means 33/33 valid entries."""
    problems: list[str] = []
    expected = {(v["instruction_type"], v["instruction_source"]) for v in variants}
    expected_texts = {
        (v["instruction_type"], v["instruction_source"]): v["instruction_text"]
        for v in variants
    }
    if not path.exists():
        return [f"missing file {path}"]
    seen: set[tuple[str, str]] = set()
    count = 0
    for lineno, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        line = line.strip()
        if not line:
            continue
        count += 1
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            problems.append(f"line {lineno}: invalid JSON: {exc}")
            continue
        missing = [f for f in REQUIRED_ENTRY_FIELDS if f not in rec]
        if missing:
            problems.append(f"line {lineno}: missing fields {missing}")
            continue
        if "error" in rec:
            problems.append(f"line {lineno}: error entry {rec['error'][:120]}")
        if rec.get("scenario_id") != scenario_id:
            problems.append(
                f"line {lineno}: scenario_id {rec.get('scenario_id')!r} != {scenario_id!r}"
            )
        key = (rec.get("instruction_type", ""), rec.get("instruction_source", ""))
        if key in seen:
            problems.append(f"line {lineno}: duplicate entry {key}")
        seen.add(key)
        if not rec.get("response_text"):
            problems.append(f"line {lineno}: empty response_text for {key}")
        want_text = expected_texts.get(key)
        if want_text is not None and rec.get("instruction_text") != want_text:
            problems.append(f"line {lineno}: instruction_text mismatch for {key}")
    missing_keys = expected - seen
    if missing_keys:
        problems.append(f"missing {len(missing_keys)} entries: {sorted(missing_keys)}")
    if count != len(variants):
        problems.append(f"entry count {count} != {len(variants)}")
    return problems


def generate_scenario(
    scenario_id: str,
    variants: list[dict[str, str]],
    api_key: str,
    max_attempts: int,
    backoff_seconds: float,
) -> tuple[int, list[str]]:
    """Generate all missing entries for one scenario. Returns (runs, errors)."""
    get_scenario(scenario_id)  # validates the id exists in scenarios.yaml
    path = FIXTURES_DIR / f"fixture_{scenario_id}.jsonl"
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    runs = 0
    errors: list[str] = []
    for variant in variants:
        key = (variant["instruction_type"], variant["instruction_source"])
        if has_entry(path, key):
            continue
        try:
            record = run_one(scenario_id, variant, api_key, max_attempts, backoff_seconds)
        except (RunnerError, RateLimitExceededError) as exc:
            errors.append(
                f"{scenario_id} {variant['instruction_type']}/"
                f"{variant['instruction_source']!r}: {type(exc).__name__}: {exc}"
            )
            print(f"  [error] {errors[-1][:200]}", file=sys.stderr, flush=True)
            continue
        written = append_record(path, record)
        if written:
            runs += 1
            print(
                f"[{scenario_id}] {record['instruction_type']}/"
                f"{record['instruction_source']!r} ok in={record['input_tokens']} "
                f"out={record['output_tokens']} lat={record['latency_ms']}ms "
                f"field={record['response_field']}",
                flush=True,
            )
        else:
            print(
                f"[{scenario_id}] {key!r} already written by another process; skipped",
                flush=True,
            )
    return runs, errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate SC scenario fixtures (33 JSONL entries per scenario)."
    )
    parser.add_argument(
        "--scenarios",
        nargs="+",
        default=DEFAULT_SCENARIOS,
        help=f"Scenario ids from scenarios.yaml (default: {' '.join(DEFAULT_SCENARIOS)})",
    )
    parser.add_argument(
        "--max-attempts",
        type=int,
        default=OUTER_MAX_ATTEMPTS,
        help="Outer attempts per entry on exhausted rate limits (runner adds its own 429 retries)",
    )
    parser.add_argument(
        "--backoff-seconds",
        type=float,
        default=OUTER_BACKOFF_SECONDS,
        help="Wait between outer attempts",
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Do not call the API; only validate existing fixtures",
    )
    args = parser.parse_args(argv)

    candidates = json.loads(CANDIDATES_PATH.read_text(encoding="utf-8"))
    prd_baselines = parse_prd_baselines()
    variants = build_variants(candidates, prd_baselines)
    expected = len(candidates) * 2 + len(prd_baselines)
    assert len(variants) == expected, (
        f"expected {expected} variants, got {len(variants)}"
    )
    print(
        f"{len(candidates)} candidates x2 + {len(prd_baselines)} PRD baselines "
        f"= {len(variants)} variants per scenario",
        flush=True,
    )

    api_key = None if args.validate_only else load_api_key()
    total_runs = 0
    all_errors: list[str] = []
    for scenario_id in args.scenarios:
        get_scenario(scenario_id)  # fail fast on unknown id
        if not args.validate_only:
            runs, errors = generate_scenario(
                scenario_id,
                variants,
                api_key,
                args.max_attempts,
                args.backoff_seconds,
            )
            total_runs += runs
            all_errors.extend(errors)
        path = FIXTURES_DIR / f"fixture_{scenario_id}.jsonl"
        problems = validate_fixture(path, scenario_id, variants)
        if problems:
            print(f"== {scenario_id}: INVALID ({len(problems)} problems) -> {path}")
            for p in problems:
                print(f"   - {p}", flush=True)
        else:
            n = len(
                [
                    line
                    for line in path.read_text(encoding="utf-8").splitlines()
                    if line.strip()
                ]
            )
            print(f"== {scenario_id}: OK ({n}/{len(variants)} entries) -> {path}", flush=True)

    print(f"runs made: {total_runs}; errors: {len(all_errors)}", flush=True)
    return 1 if all_errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
