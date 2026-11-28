"""CLI search interface for the Semantic Coercion (SC) candidates.json file.

Search candidates by intent (keyword search over phrase, intended_behavior,
expanded_baseline, applicable_contexts), by exact phrase, by applicable
context, or list everything.

Usage:
    python -m sc.search search --intent "ask clarifying questions systematically"
    python -m sc.search search --phrase "Falsify"
    python -m sc.search search --context "debugging"
    python -m sc.search search --all
    python sc/search.py search --all --json

Each result reports: phrase, intended_behavior, evidence_status, trade-offs,
failure_modes, applicable_contexts (plus provenance; --json includes every
field of the source record).

Field mapping from candidates.json:
    trade-offs      <- contraindications
    failure_modes   <- discovery_signal
    evidence_status <- candidate's own "evidence_status" key once calibration
                       runs record one; otherwise "uncalibrated".
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

DEFAULT_CANDIDATES_PATH = Path(__file__).resolve().with_name("candidates.json")

# Fields searched by --intent, per the CLI contract.
INTENT_SEARCH_FIELDS = (
    "phrase",
    "intended_behavior",
    "expanded_baseline",
    "applicable_contexts",
)

UNCALIBRATED = "uncalibrated"


def load_candidates(path: str | Path) -> list[dict[str, Any]]:
    """Load and validate the candidates list from a JSON file."""
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"{path}: expected a JSON list of candidates")
    for i, entry in enumerate(data):
        if not isinstance(entry, dict) or "phrase" not in entry:
            raise ValueError(f"{path}: entry {i} is not an object with a 'phrase' key")
    return data


def _field_text(entry: dict[str, Any], field: str) -> str:
    value = entry.get(field, "")
    if isinstance(value, list):
        return " ".join(str(item) for item in value)
    return str(value)


def intent_text(entry: dict[str, Any]) -> str:
    """Lowercased text of all --intent-searchable fields joined together."""
    return " ".join(_field_text(entry, f) for f in INTENT_SEARCH_FIELDS).lower()


def _term_pattern(term: str) -> re.Pattern[str]:
    """Regex for one query term.

    Terms of length >= 4 match as a word-start prefix (so "debug" matches
    "debugging" and "question" matches "questions"); shorter terms require a
    whole-word match (so "ask" does not match "task").
    """
    term = term.lower()
    if len(term) >= 4:
        return re.compile(r"\b" + re.escape(term) + r"\w*")
    return re.compile(r"\b" + re.escape(term) + r"\b")


def intent_match_score(entry: dict[str, Any], intent: str) -> int:
    """Number of distinct intent terms found in the searchable fields.

    0 means no match. A full-phrase substring hit adds a bonus so exact
    multi-word queries rank above incidental single-term hits.
    """
    text = intent_text(entry)
    terms = [t for t in intent.lower().split() if t]
    if not terms:
        return 0
    score = sum(1 for t in terms if _term_pattern(t).search(text))
    if score and intent.lower() in text:
        score += len(terms)
    return score


def context_matches(entry: dict[str, Any], context: str) -> bool:
    """True if any applicable_contexts tag contains the query (case-insensitive)."""
    query = context.lower()
    return any(query in str(tag).lower() for tag in entry.get("applicable_contexts", []))


def phrase_exact_match(entry: dict[str, Any], phrase: str) -> bool:
    return str(entry.get("phrase", "")).lower() == phrase.lower()


def phrase_substring_match(entry: dict[str, Any], phrase: str) -> bool:
    return phrase.lower() in str(entry.get("phrase", "")).lower()


def to_output(entry: dict[str, Any]) -> dict[str, Any]:
    """Shape a raw candidate record into the CLI output format.

    Output keys: phrase, intended_behavior, evidence_status, trade_offs,
    failure_modes, applicable_contexts — plus provenance. The full source
    record is preserved under "raw" for --json consumers.
    """
    return {
        "phrase": entry.get("phrase", ""),
        "intended_behavior": entry.get("intended_behavior", ""),
        "evidence_status": entry.get("evidence_status", UNCALIBRATED),
        "trade_offs": entry.get("contraindications", ""),
        "failure_modes": entry.get("discovery_signal", ""),
        "applicable_contexts": entry.get("applicable_contexts", []),
        "provenance": entry.get("provenance", ""),
        "raw": entry,
    }


def run_search(
    candidates: list[dict[str, Any]],
    *,
    intent: str | None = None,
    phrase: str | None = None,
    phrase_exact: bool = True,
    context: str | None = None,
    all_entries: bool = False,
) -> list[dict[str, Any]]:
    """Apply filters; returns matched raw entries, best-first.

    When --intent is given, results are ranked by intent_match_score
    (descending, then phrase). Other filters are applied as predicates.
    ``phrase_exact`` selects exact vs substring phrase matching (substring is
    the fallback when no candidate matches the phrase exactly).
    """
    if all_entries and not (intent or phrase or context):
        return list(candidates)

    scored: list[tuple[int, dict[str, Any]]] = []
    for entry in candidates:
        if intent is not None:
            score = intent_match_score(entry, intent)
            if score == 0:
                continue
        else:
            score = 0
        if phrase is not None:
            hit = phrase_exact_match(entry, phrase) if phrase_exact else phrase_substring_match(entry, phrase)
            if not hit:
                continue
        if context is not None and not context_matches(entry, context):
            continue
        scored.append((score, entry))

    scored.sort(key=lambda pair: (-pair[0], str(pair[1].get("phrase", "")).lower()))
    return [entry for _, entry in scored]


def print_text(results: list[dict[str, Any]], *, query_desc: str, verbose: bool = False) -> None:
    """Human-readable output: one block per candidate with the output fields."""
    print(f"{len(results)} candidate(s) — {query_desc}")
    for i, entry in enumerate(results, 1):
        out = to_output(entry)
        contexts = out["applicable_contexts"]
        contexts_str = ", ".join(str(c) for c in contexts) if contexts else "(none)"
        print()
        print(f"[{i}] phrase: {out['phrase']}")
        print(f"    intended_behavior: {out['intended_behavior']}")
        print(f"    evidence_status: {out['evidence_status']}")
        print(f"    trade-offs: {out['trade_offs']}")
        print(f"    failure_modes: {out['failure_modes']}")
        print(f"    applicable_contexts: {contexts_str}")
        print(f"    provenance: {out['provenance']}")
        if verbose:
            print(f"    expanded_baseline: {entry.get('expanded_baseline', '')}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="search",
        description="Search SC candidates.json by intent, exact phrase, context, or list all.",
    )
    parser.add_argument(
        "command",
        nargs="?",
        default="search",
        choices=["search"],
        help="command to run (only 'search' is supported)",
    )
    parser.add_argument(
        "--intent",
        default=None,
        help="keyword/substring search over phrase, intended_behavior, "
        "expanded_baseline, applicable_contexts; results ranked by term coverage",
    )
    parser.add_argument(
        "--phrase",
        default=None,
        help="exact (case-insensitive) match on the candidate phrase",
    )
    parser.add_argument(
        "--context",
        default=None,
        help="filter by applicable_contexts (case-insensitive substring of a context tag)",
    )
    parser.add_argument("--all", action="store_true", help="list all candidates with metadata")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of text")
    parser.add_argument("--verbose", action="store_true", help="also show expanded_baseline")
    parser.add_argument(
        "--candidates",
        default=os.environ.get("SC_CANDIDATES_PATH", str(DEFAULT_CANDIDATES_PATH)),
        help="path to candidates.json (default: %(default)s)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if not (args.all or args.intent or args.phrase or args.context):
        print(
            "error: provide at least one of --intent, --phrase, --context, or --all",
            file=sys.stderr,
        )
        build_parser().print_help(sys.stderr)
        return 2

    candidates = load_candidates(args.candidates)

    # --phrase falls back to substring matches (clearly labeled) when no
    # candidate matches the phrase exactly, so near-misses still surface.
    phrase_exact = True
    phrase_fallback = False
    if args.phrase is not None and not any(phrase_exact_match(c, args.phrase) for c in candidates):
        phrase_exact = False
        phrase_fallback = True

    matched = run_search(
        candidates,
        intent=args.intent,
        phrase=args.phrase,
        phrase_exact=phrase_exact,
        context=args.context,
        all_entries=args.all,
    )

    if args.json:
        print(json.dumps([to_output(e) for e in matched], indent=2, ensure_ascii=False))
    else:
        desc_parts = []
        if args.intent:
            desc_parts.append(f'intent "{args.intent}"')
        if args.phrase:
            desc_parts.append(
                f'phrase "{args.phrase}"' + (" (substring fallback, no exact match)" if phrase_fallback else " (exact)")
            )
        if args.context:
            desc_parts.append(f'context "{args.context}"')
        if args.all and not (args.intent or args.phrase or args.context):
            desc_parts.append("all candidates")
        print_text(matched, query_desc=", ".join(desc_parts) or "search", verbose=args.verbose)

    return 0 if matched else 1


if __name__ == "__main__":
    raise SystemExit(main())
