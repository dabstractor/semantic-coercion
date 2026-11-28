"""Generate an SC fixture JSONL for one scenario against NVIDIA NIM.

Runs every compact candidate and its expanded baseline from
``sc/candidates.json`` plus the three PRD §2 operating-rule baselines
against the given scenario (default ``s07``) via ``sc.runner.run_scenario``
and writes 33 JSONL entries to ``sc/fixtures/fixture_<id>.jsonl``.

Entry schema (matches fixture_s08..s12):
    scenario_id, instruction_type, instruction_source, instruction_text,
    response_text, input_tokens, output_tokens, latency_ms, model, timestamp

Ordering: compact/baseline interleaved per candidate, then the 3 PRD
baselines. The output file is rewritten after each successful call, and
already-completed entries in an existing output file are reused (resume).

Usage:
    python generate_fixtures.py --scenario-id s07
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from sc.runner import RunnerError, run_scenario  # noqa: E402

CANDIDATES_PATH = ROOT / "sc" / "candidates.json"
SCENARIOS_PATH = ROOT / "sc" / "scenarios.yaml"
PRD_PATH = ROOT / "mdd-semantic-coercion-prd-v0.2.md"
AUTH_PATH = Path.home() / ".pi" / "agent" / "auth.json"
FIXTURES_DIR = ROOT / "sc" / "fixtures"

PRD_BASELINE_SECTIONS = (
    "Human communication",
    "Judgment and engineering",
    "Autonomous work",
)

# Extra top-level retries per entry on top of the runner's built-in 429
# backoff (runner already retries 429s with 60s backoff, 3 times).
MAX_ENTRY_ATTEMPTS = 3
RETRY_SLEEP_SECONDS = 15.0


def load_api_key() -> str:
    import os

    env_key = os.environ.get("NVIDIA_NIM_API_KEY")
    if env_key:
        return env_key
    data = json.loads(AUTH_PATH.read_text(encoding="utf-8"))
    key = (data.get("nvidia-nim") or {}).get("key")
    if not key:
        raise SystemExit(f"No nvidia-nim key found in {AUTH_PATH}")
    return key


def load_prd_baselines(prd_path: Path = PRD_PATH) -> list[tuple[str, str]]:
    """Extract the §2 blockquote text for each PRD operating-rule baseline."""
    prd = prd_path.read_text(encoding="utf-8")
    baselines: list[tuple[str, str]] = []
    for name in PRD_BASELINE_SECTIONS:
        match = re.search(
            r"### " + re.escape(name) + r"\n\n((?:>.*\n)+)", prd
        )
        if not match:
            raise SystemExit(f"Could not find PRD section {name!r} in {prd_path}")
        text = " ".join(
            line[2:].strip() for line in match.group(1).strip().split("\n")
        )
        baselines.append((name, text))
    return baselines


def build_instruction_specs(
    candidates: list[dict], prd_baselines: list[tuple[str, str]]
) -> list[dict]:
    """33 specs: compact+baseline interleaved per candidate, then PRD baselines."""
    specs: list[dict] = []
    for cand in candidates:
        phrase = cand["phrase"]
        specs.append(
            {
                "instruction_type": "compact",
                "instruction_source": phrase,
                "instruction_text": f"{phrase} - {cand['intended_behavior']}",
            }
        )
        specs.append(
            {
                "instruction_type": "baseline",
                "instruction_source": phrase,
                "instruction_text": cand["expanded_baseline"],
            }
        )
    for name, text in prd_baselines:
        specs.append(
            {
                "instruction_type": "prd_baseline",
                "instruction_source": name,
                "instruction_text": text,
            }
        )
    return specs


def spec_key(spec: dict) -> tuple[str, str]:
    return (spec["instruction_type"], spec["instruction_source"])


def load_existing(path: Path) -> dict[tuple[str, str], dict]:
    if not path.exists():
        return {}
    done: dict[tuple[str, str], dict] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        entry = json.loads(line)
        done[(entry["instruction_type"], entry["instruction_source"])] = entry
    return done


def write_fixture(path: Path, entries: list[dict]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for entry in entries:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    tmp.replace(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario-id", default="s07")
    parser.add_argument(
        "--output",
        default=None,
        help="Output JSONL path (default: sc/fixtures/fixture_<id>.jsonl)",
    )
    parser.add_argument("--candidates", default=str(CANDIDATES_PATH))
    parser.add_argument("--prd-path", default=str(PRD_PATH))
    args = parser.parse_args(argv)

    scenario_id = args.scenario_id
    output_path = Path(args.output) if args.output else FIXTURES_DIR / f"fixture_{scenario_id}.jsonl"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    candidates = json.loads(Path(args.candidates).read_text(encoding="utf-8"))
    if len(candidates) != 15:
        raise SystemExit(f"Expected 15 candidates, got {len(candidates)}")
    prd_baselines = load_prd_baselines(Path(args.prd_path))
    specs = build_instruction_specs(candidates, prd_baselines)
    assert len(specs) == 33, len(specs)

    api_key = load_api_key()
    done = load_existing(output_path)
    entries: list[dict] = []
    errors: list[str] = []

    for i, spec in enumerate(specs, 1):
        key = spec_key(spec)
        if key in done:
            entries.append(done[key])
            print(f"[{i:2d}/33] skip (exists) {key[0]}: {key[1]}", flush=True)
            continue

        last_exc: Exception | None = None
        result = None
        for attempt in range(1, MAX_ENTRY_ATTEMPTS + 1):
            try:
                result = run_scenario(
                    scenario_id,
                    instruction=spec["instruction_text"],
                    api_key=api_key,
                    scenarios_path=SCENARIOS_PATH,
                )
                last_exc = None
                break
            except RunnerError as exc:
                last_exc = exc
                print(
                    f"[{i:2d}/33] attempt {attempt} failed for "
                    f"{key[0]}: {key[1]}: {exc}",
                    flush=True,
                )
                if attempt < MAX_ENTRY_ATTEMPTS:
                    time.sleep(RETRY_SLEEP_SECONDS)
        if result is None:
            errors.append(f"{key[0]}: {key[1]}: {last_exc}")
            continue

        entries.append(
            {
                "scenario_id": scenario_id,
                "instruction_type": spec["instruction_type"],
                "instruction_source": spec["instruction_source"],
                "instruction_text": spec["instruction_text"],
                "response_text": result.text,
                "input_tokens": result.input_tokens,
                "output_tokens": result.output_tokens,
                "latency_ms": result.latency_ms,
                "model": result.model,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
        write_fixture(output_path, entries)
        print(
            f"[{i:2d}/33] ok {key[0]}: {key[1]} "
            f"({result.input_tokens}->{result.output_tokens} tok, "
            f"{result.latency_ms:.0f} ms)",
            flush=True,
        )

    write_fixture(output_path, entries)
    print(f"\nWrote {len(entries)}/33 entries to {output_path}", flush=True)
    if errors:
        print("ERRORS:", flush=True)
        for err in errors:
            print(f"  - {err}", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
