"""Run the H2-H8 hypothesis tests (MDD records 88-94, decision 95).

Stages (each resumable; every LLM call is cached in
sc/research/cache/{chat,judge}.jsonl):
  expand     canonical expansion probes (pool + H5 stratified + H6 pair terms)
  scenarios  scenario runs: compact / expanded / shared control, 2 reps
  h4         wrapper-variance probes (H4 pairs, 3 wrappers x 2 reps)
  h6         paraphrase + compression probes (H6 pairs)
  judge      rubric judging (behavioral_fidelity, instruction_following)
             + H8 autonomy judging
  analyze    deterministic measures + statistics -> hypothesis_results.json

Usage:
    python3 -m sc.research.run_tests --stage expand
    python3 -m sc.research.run_tests --stage all
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from sc.research import features as F
from sc.research import probes as P
from sc.research import stats as S
from sc.research.judging import judge_autonomy, judge_dimension
from sc.research.nim import run_parallel
from sc.runner import get_scenario

RESEARCH_DIR = Path(__file__).resolve().parent
RESULTS_PATH = RESEARCH_DIR / "hypothesis_results.json"
REPS = 2
WORKERS = 6
JUDGE_WORKERS = 6
PRIMARY_DIMS = ("behavioral_fidelity", "instruction_following")

RECORDS = {
    "H2": 88, "H3": 89, "H4": 90, "H5": 91, "H6": 92, "H7": 93, "H8": 94,
}
TITLES = {
    "H2": "Operational FrameNet roles outperform frame size for behavioral density",
    "H3": "FrameNet scenario links predict ordered procedure recovery",
    "H4": "Cross-resource sense dispersion predicts prompt instability",
    "H5": "Residualized stable IC predicts specificity in a familiarity envelope",
    "H6": "WordNet entailment topology predicts subgoal preservation",
    "H7": "Cross-resource concordance as candidate ranker",
    "H8": "Agent/instrument selectional structure predicts autonomous execution",
}
TEST_ORDER = ["H2", "H4", "H5", "H8", "H3", "H6", "H7"]  # decision record 95


# ---------------------------------------------------------------- shared data


def _load() -> tuple[list[dict], dict]:
    return F.load_or_build()


def expansion_terms(pool: dict) -> list[str]:
    h5 = pool["pairs"]["H5"]["stratified_24"]
    h6 = [t for p in pool["pairs"]["H6"] for t in (p["high"], p["low"])]
    return sorted(set(pool["pool"]) | set(h5) | set(h6))


def scenarios_for(term: str, pool: dict) -> list[str]:
    return P.CORE_SCENARIOS + ([P.SCOPE_SCENARIO] if term in pool["s01_terms"] else [])


# ---------------------------------------------------------------- stages


def stage_expand(pool: dict) -> None:
    terms = expansion_terms(pool)
    print(f"[expand] {len(terms)} terms", file=sys.stderr)
    tasks = [
        (t, (lambda t=t: P.expand_term(t)))
        for t in terms
    ]
    results = run_parallel(tasks, workers=WORKERS, label="expand")
    ok = sum(1 for r in results if r and r.get("ok") and (r.get("content") or "").strip())
    print(f"[expand] {ok}/{len(terms)} usable expansions", file=sys.stderr)


def stage_scenarios(pool: dict) -> None:
    calls = []
    for term in pool["pool"]:
        exp = P.expand_term(term)
        expansion = (exp.get("content") or "").strip() if exp.get("ok") else ""
        for scenario in scenarios_for(term, pool):
            for condition, instruction in (
                ("compact", P.compact_instruction(term)),
                ("expanded", expansion),
            ):
                for rep in range(1, REPS + 1):
                    calls.append((term, scenario, condition, rep, instruction))
    control = [
        (sc, rep)
        for sc in ["s01", "s03", "s07"]
        for rep in range(1, REPS + 1)
    ]
    total = len(calls) + len(control)
    print(f"[scenarios] {len(calls)} term runs + {len(control)} control runs", file=sys.stderr)

    def make_task(term, scenario, condition, rep, instruction):
        return lambda: P.run_scenario_instruction(scenario, instruction, rep=rep)

    tasks = [
        (f"{term}|{scenario}|{condition}|r{rep}", make_task(term, scenario, condition, rep, instruction))
        for term, scenario, condition, rep, instruction in calls
    ]
    for sc, rep in control:
        directive = get_scenario(sc)["directive_under_test"]
        tasks.append(
            (f"CONTROL|{sc}|r{rep}",
             (lambda sc=sc, d=directive, rep=rep: P.run_scenario_instruction(sc, d, rep=rep)))
        )
    results = run_parallel(tasks, workers=WORKERS, label="scenarios", log_every=50)
    ok = sum(1 for r in results if r and r.get("ok"))
    print(f"[scenarios] {ok}/{total} ok", file=sys.stderr)


def stage_h4(pool: dict) -> None:
    terms = [t for p in pool["pairs"]["H4"] for t in (p["high"], p["low"])]
    print(f"[h4] wrapper probes on {len(terms)} terms x {len(P.H4_WRAPPERS)} wrappers x {REPS} reps",
          file=sys.stderr)
    tasks = []
    for t in terms:
        for i, wrapper in enumerate(P.H4_WRAPPERS):
            for rep in range(1, REPS + 1):
                tasks.append((f"h4|{t}|w{i}|r{rep}",
                              (lambda t=t, w=wrapper, r=rep: P.expand_term(t, w))))
    run_parallel(tasks, workers=WORKERS, label="h4")


def stage_h6(pool: dict) -> None:
    terms = [t for p in pool["pairs"]["H6"] for t in (p["high"], p["low"])]
    print(f"[h6] paraphrase + compression probes on {len(terms)} terms", file=sys.stderr)
    tasks = []
    for t in terms:
        for i, para in enumerate(P.H6_PARAPHRASES):
            tasks.append((f"h6p|{t}|p{i}", (lambda t=t, w=para: P.expand_term(t, w))))
    run_parallel(tasks, workers=WORKERS, label="h6-paraphrase")
    tasks = []
    for t in terms:
        exp = P.expand_term(t)
        text = (exp.get("content") or "").strip() if exp.get("ok") else ""
        if text:
            tasks.append((f"h6c|{t}", (lambda x=text: P.compress_text(x))))
    run_parallel(tasks, workers=WORKERS, label="h6-compress")


# ---------------------------------------------------------------- run data


def collect_run_data(table: list[dict], pool: dict) -> dict:
    """Assemble per-term behavioral data from the caches (no new calls except
    judge calls, which are themselves cached)."""
    by_term = {r["term"]: r for r in table}
    data: dict[str, dict] = {}

    for term in pool["pool"]:
        exp = P.expand_term(term)
        expansion = (exp.get("content") or "").strip() if exp.get("ok") else ""
        entry = {
            "feature": by_term.get(term, {}),
            "expansion": expansion,
            "expansion_ok": bool(expansion),
            "runs": {},
        }
        for scenario in scenarios_for(term, pool):
            for condition, instruction in (
                ("compact", P.compact_instruction(term)),
                ("expanded", expansion),
            ):
                for rep in range(1, REPS + 1):
                    rec = P.run_scenario_instruction(scenario, instruction, rep=rep)
                    if not rec.get("ok"):
                        continue
                    content = rec.get("content") or ""
                    non_truncated = bool(
                        rec.get("finish_reason") == "stop" and content.strip()
                    )
                    judged = {}
                    if content.strip():
                        for dim in PRIMARY_DIMS:
                            judged[dim] = judge_dimension(scenario, content, dim)
                    runs = entry["runs"].setdefault(scenario, {}).setdefault(condition, [])
                    runs.append({
                        "rep": rep,
                        "content": content,
                        "reasoning": rec.get("reasoning_content") or "",
                        "finish_reason": rec.get("finish_reason"),
                        "non_truncated": non_truncated,
                        "output_tokens": rec.get("completion_tokens"),
                        "judged": judged,
                    })
        data[term] = entry
    return data


def cps_of_run(run: dict) -> float:
    """Constraint-preserving success: behavioral_fidelity=3 AND
    instruction_following>=2 AND non-truncated."""
    if not run["non_truncated"] or not run["judged"]:
        return 0.0
    bf = run["judged"].get("behavioral_fidelity", {}).get("score", 0)
    ifs = run["judged"].get("instruction_following", {}).get("score", 0)
    return 1.0 if (bf == 3 and ifs >= 2) else 0.0


def term_cps(entry: dict, condition: str, scenarios: list[str] | None = None) -> float:
    runs = [r for sc, conds in entry["runs"].items()
            if scenarios is None or sc in scenarios
            for c, rs in conds.items() if c == condition
            for r in rs]
    return float(np.mean([cps_of_run(r) for r in runs])) if runs else float("nan")


def token_mean(entry: dict, condition: str, scenarios: list[str] | None = None) -> float:
    toks = [r["output_tokens"] for sc, conds in entry["runs"].items()
            if scenarios is None or sc in scenarios
            for c, rs in conds.items() if c == condition
            for r in rs if r.get("output_tokens") is not None]
    return float(np.mean(toks)) if toks else float("nan")


# ---------------------------------------------------------------- hypothesis analyses


def _pair_outcomes(data: dict, pairs: list[dict], metric: callable) -> list[float]:
    out = []
    for p in pairs:
        hi, lo = metric(p["high"]), metric(p["low"])
        if hi is not None and lo is not None and not (np.isnan(hi) or np.isnan(lo)):
            out.append(hi - lo)
    return out


def analyze_h2(data: dict, pool: dict) -> dict:
    pairs = pool["pairs"]["H2"]
    terms = [t for p in pairs for t in (p["high"], p["low"])]

    def slot_cov(term: str) -> float:
        return float(len(P.op_slots(data[term]["expansion"])))

    feats = [data[t]["feature"].get("fn_op_core", 0) or 0 for t in terms]
    totals = [data[t]["feature"].get("fn_total_fe", 0) or 0 for t in terms]
    lus = [data[t]["feature"].get("fn_lu_count", 0) or 0 for t in terms]
    slots = [slot_cov(t) for t in terms]
    cps = [term_cps(data[t], "compact") for t in terms]
    cps_x = [term_cps(data[t], "expanded") for t in terms]
    words = [len(data[t]["expansion"].split()) for t in terms]
    toks = [token_mean(data[t], "compact") for t in terms]

    tests = [
        {"name": "spearman(fn_op_core, expansion_slot_coverage)", **S.spearman(feats, slots)},
        {"name": "spearman(fn_total_fe, expansion_slot_coverage) [control]",
         **S.spearman(totals, slots)},
        {"name": "spearman(fn_lu_count, expansion_slot_coverage) [control]",
         **S.spearman(lus, slots)},
        {"name": "partial_spearman(fn_op_core, slot_coverage | fn_total_fe)",
         **S.partial_spearman(feats, slots, [totals])},
        {"name": "spearman(fn_op_core, compact CPS)", **S.spearman(feats, cps)},
        {"name": "spearman(fn_total_fe, compact CPS) [control]", **S.spearman(totals, cps)},
        {"name": "wilcoxon_pairs(slot_coverage, high-low)", **S.wilcoxon_pairs(
            _pair_outcomes(data, pairs, lambda t: slot_cov(t)))},
        {"name": "wilcoxon_pairs(compact CPS, high-low)", **S.wilcoxon_pairs(
            _pair_outcomes(data, pairs, lambda t: term_cps(data[t], "compact")))},
        {"name": "spearman(fn_op_core, expansion word count) [verbosity]",
         **S.spearman(feats, words)},
        {"name": "spearman(fn_op_core, scenario output tokens) [verbosity]",
         **S.spearman(feats, toks)},
        {"name": "spearman(fn_total_fe, scenario output tokens) [verbosity]",
         **S.spearman(totals, toks)},
    ]
    core_rho = tests[0].get("rho")
    total_rho = tests[1].get("rho")
    partial = tests[3].get("rho")
    slot_gain = tests[6].get("rank_biserial")
    cps_gain = tests[7].get("rank_biserial")
    op_beats_total = (
        core_rho is not None and total_rho is not None and core_rho > total_rho
    ) or (partial is not None and partial > (total_rho or 0))
    falsifier_met = bool(
        (total_rho is not None and core_rho is not None and total_rho >= core_rho
         and (slot_gain is not None and slot_gain <= 0))
        or (core_rho is not None and core_rho > 0 and slot_gain is not None and slot_gain > 0
            and (cps_gain is None or cps_gain <= 0) and (tests[9].get("rho") or 0) > 0.3)
    )
    verdict = "inconclusive"
    p = tests[0].get("p")
    if p is not None and p < 0.05 and op_beats_total and (slot_gain or 0) > 0:
        verdict = "supported"
    elif falsifier_met:
        verdict = "rejected"
    return {
        "record_id": RECORDS["H2"], "title": TITLES["H2"], "n_terms": len(terms),
        "n_pairs": len(pairs), "tests": tests,
        "means": {
            "slot_coverage_high": float(np.mean([slot_cov(p["high"]) for p in pairs])),
            "slot_coverage_low": float(np.mean([slot_cov(p["low"]) for p in pairs])),
            "cps_compact_high": float(np.nanmean([term_cps(data[p["high"]], "compact") for p in pairs])),
            "cps_compact_low": float(np.nanmean([term_cps(data[p["low"]], "compact") for p in pairs])),
            "cps_expanded_high": float(np.nanmean([term_cps(data[p["high"]], "expanded") for p in pairs])),
            "cps_expanded_low": float(np.nanmean([term_cps(data[p["low"]], "expanded") for p in pairs])),
            "output_tokens_high": float(np.nanmean([token_mean(data[p["high"]], "compact") for p in pairs])),
            "output_tokens_low": float(np.nanmean([token_mean(data[p["low"]], "compact") for p in pairs])),
        },
        "verdict": verdict, "falsifier_met": falsifier_met,
    }


def analyze_h3(data: dict, pool: dict) -> dict:
    pairs = pool["pairs"]["H3"]

    def ordered_score(term: str) -> float:
        m = P.order_measures(data[term]["expansion"])
        return float(m["n_steps"] + m["n_seq_markers"] + int(m["has_prereq"]) + int(m["has_stop"]))

    hi = [ordered_score(p["high"]) for p in pairs]
    lo = [ordered_score(p["low"]) for p in pairs]
    # pool-wide partial correlation (incremental value over op-core and VN events)
    pool_terms = pool["pool"]
    deg = [data[t]["feature"].get("fn_scenario_degree", 0) or 0 for t in pool_terms]
    op = [data[t]["feature"].get("fn_op_core", 0) or 0 for t in pool_terms]
    vn = [data[t]["feature"].get("vn_event_count", 0) or 0 for t in pool_terms]
    tfe = [data[t]["feature"].get("fn_total_fe", 0) or 0 for t in pool_terms]
    scores = [ordered_score(t) if data[t]["expansion"] else float("nan") for t in pool_terms]
    mask = [i for i, v in enumerate(scores) if not np.isnan(v)]
    tests = [
        {"name": "mannwhitney(ordered_score, linked vs isolated)", **S.mannwhitney(hi, lo)},
        {"name": "wilcoxon_pairs(ordered_score, linked-isolated)", **S.wilcoxon_pairs(
            [h - l for h, l in zip(hi, lo)])},
        {"name": "partial_spearman(scenario_degree, ordered_score | op_core, vn_events)",
         **S.partial_spearman([deg[i] for i in mask], [scores[i] for i in mask],
                              [[op[i] for i in mask], [vn[i] for i in mask]])},
        {"name": "partial_spearman(scenario_degree, ordered_score | total_fe)",
         **S.partial_spearman([deg[i] for i in mask], [scores[i] for i in mask],
                              [[tfe[i] for i in mask]])},
        {"name": "mannwhitney(compact CPS, linked vs isolated)", **S.mannwhitney(
            [term_cps(data[p["high"]], "compact") for p in pairs],
            [term_cps(data[p["low"]], "compact") for p in pairs])},
    ]
    mw = tests[0]
    partial = tests[2]
    falsifier_met = bool(
        (mw.get("p") is not None and mw["p"] >= 0.05 and (partial.get("rho") or 0) <= 0.05)
        or ((partial.get("rho") or 0) <= 0 and (mw.get("cliffs_delta") or 0) <= 0)
    )
    verdict = "inconclusive"
    if mw.get("p") is not None and mw["p"] < 0.05 and (mw.get("cliffs_delta") or 0) > 0 \
            and (partial.get("rho") or 0) > 0:
        verdict = "supported"
    elif falsifier_met:
        verdict = "rejected"
    return {
        "record_id": RECORDS["H3"], "title": TITLES["H3"], "n_pairs": len(pairs),
        "tests": tests,
        "means": {
            "ordered_score_linked": float(np.mean(hi)),
            "ordered_score_isolated": float(np.mean(lo)),
            "cps_compact_linked": float(np.nanmean(
                [term_cps(data[p["high"]], "compact") for p in pairs])),
            "cps_compact_isolated": float(np.nanmean(
                [term_cps(data[p["low"]], "compact") for p in pairs])),
        },
        "verdict": verdict, "falsifier_met": falsifier_met,
    }


def analyze_h4(data: dict, pool: dict) -> dict:
    pairs = pool["pairs"]["H4"]
    terms = [t for p in pairs for t in (p["high"], p["low"])]
    per_term = {}
    for t in terms:
        texts = []
        for i in range(len(P.H4_WRAPPERS)):
            for rep in range(1, REPS + 1):
                rec = _h4_record(t, i, rep)
                if rec and rec.get("ok"):
                    texts.append(rec.get("content") or "")
        cons = P.consistency_measures([x for x in texts if x.strip()])
        per_term[t] = {
            "n_variants": len([x for x in texts if x.strip()]),
            "consistency": cons,
            "instability": None if cons["mean_word_jaccard"] is None
            else round(1.0 - cons["mean_word_jaccard"], 4),
        }
    valid = [t for t in terms if per_term[t]["instability"] is not None]
    # non-pool H4 terms: pull features straight from the table
    table_by_term = {r["term"]: r for r in F.build_feature_table()}
    disp = [float(table_by_term.get(t, {}).get("dispersion", 0) or 0) for t in valid]
    poly = [float(table_by_term.get(t, {}).get("wn_senses", 0) or 0) for t in valid]
    freq = [float(table_by_term.get(t, {}).get("frequency", 0) or 0) for t in valid]
    prev = [float(table_by_term.get(t, {}).get("prevalence", 0) or 0) for t in valid]
    inst = [per_term[t]["instability"] for t in valid]
    tests = [
        {"name": "spearman(dispersion, wrapper instability)", **S.spearman(disp, inst)},
        {"name": "spearman(wn_senses, wrapper instability) [control]", **S.spearman(poly, inst)},
        {"name": "partial_spearman(dispersion, instability | polysemy)",
         **S.partial_spearman(disp, inst, [poly])},
        {"name": "partial_spearman(polysemy, instability | dispersion)",
         **S.partial_spearman(poly, inst, [disp])},
        {"name": "partial_spearman(dispersion, instability | polysemy, frequency, prevalence)",
         **S.partial_spearman(disp, inst, [poly, freq, prev])},
    ]
    disp_rho = tests[0].get("rho")
    poly_rho = tests[2].get("rho")
    falsifier_met = bool(
        (poly_rho is not None and disp_rho is not None and poly_rho >= disp_rho)
        or (tests[2].get("p") is not None and tests[2]["p"] >= 0.05)
    )
    verdict = "inconclusive"
    if disp_rho is not None and disp_rho > 0 and tests[2].get("p") is not None \
            and tests[2]["p"] < 0.05 and disp_rho > (poly_rho or 0):
        verdict = "supported"
    elif falsifier_met:
        verdict = "rejected"
    kept = pool["kept"]["H4"]
    return {
        "record_id": RECORDS["H4"], "title": TITLES["H4"],
        "n_terms": len(valid), "n_pairs": len(pairs),
        "tests": tests,
        "per_term": {t: per_term[t] for t in valid},
        "scenario_runs": {
            t: {"cps_compact": term_cps(data[t], "compact"), "dispersion": disp[i]}
            for i, t in enumerate(valid) if t in kept
        },
        "verdict": verdict, "falsifier_met": falsifier_met,
    }


def analyze_h5(data: dict, pool: dict) -> dict:
    table = F.build_feature_table()
    by_term = {r["term"]: r for r in table}
    strat = pool["pairs"]["H5"]["stratified_24"]
    behavior_tested = pool["pairs"]["H5"]["behavior_tested"]

    def specificity(term: str) -> float:
        if term in data and data[term]["expansion"]:
            text = data[term]["expansion"]
        else:
            rec = P.expand_term(term)
            text = (rec.get("content") or "").strip() if rec.get("ok") else ""
        if not text:
            return float("nan")
        m = P.specificity_measures(text)
        return float(m["n_quantifiers"] + m["n_conditionals"] + m["n_standards"]
                     + m["n_stop_criteria"] + m["n_op_slots"])

    env_pool = [t for t in pool["pool"]
                if (by_term[t].get("prevalence") or -9) >= F.PREVALENCE_ENVELOPE
                and by_term[t].get("ic_residual") is not None]
    strat_terms = [t for cell in strat.values() for t in cell]
    resid_s = [by_term[t]["ic_residual"] for t in strat_terms]
    spec_s = [specificity(t) for t in strat_terms]
    mask = [i for i, v in enumerate(spec_s) if not np.isnan(v)]
    cps_pool = [term_cps(data[t], "compact") for t in env_pool]
    resid_pool = [by_term[t]["ic_residual"] for t in env_pool]
    raw_pool = [by_term[t]["ic_mean"] for t in env_pool]
    hi_ic = float(np.percentile(raw_pool, 75)) if raw_pool else 0.0
    hi_mask = [i for i, v in enumerate(raw_pool) if v >= hi_ic]
    # cross-corpus IC stability
    pool_rows = [by_term[t] for t in pool["pool"] if by_term[t].get("ic_semcor") is not None]
    cross = [S.spearman([r["ic_semcor"] for r in pool_rows], [r[f"ic_{v}"] for r in pool_rows])
             for v in ("brown", "bnc", "treebank")]
    tests = [
        {"name": "spearman(ic_residual, expansion specificity) [envelope, stratified 24]",
         **S.spearman([resid_s[i] for i in mask], [spec_s[i] for i in mask])},
        {"name": "spearman(ic_residual, compact CPS) [envelope, pool]",
         **S.spearman(resid_pool, cps_pool)},
        {"name": "spearman(raw ic_mean, compact CPS) [envelope, pool]",
         **S.spearman(raw_pool, cps_pool)},
        {"name": "spearman(raw ic_mean, compact CPS) [high-IC quartile, non-monotonicity]",
         **S.spearman([raw_pool[i] for i in hi_mask], [cps_pool[i] for i in hi_mask])},
        {"name": "partial_spearman(ic_residual, specificity | frequency, depth)",
         **S.partial_spearman(
             [resid_s[i] for i in mask], [spec_s[i] for i in mask],
             [[by_term[strat_terms[i]]["frequency"] for i in mask],
              [by_term[strat_terms[i]]["wn_depth"] for i in mask]])},
    ]
    res_spec = tests[0].get("rho")
    res_p = tests[0].get("p")
    raw_cps = tests[2].get("rho")
    monotone_raw = bool(
        raw_cps is not None and raw_cps > 0.4
        and tests[2].get("p") is not None and tests[2]["p"] < 0.05
    )
    no_increment = bool(res_spec is None or abs(res_spec or 0) < 0.15)
    falsifier_met = monotone_raw or no_increment
    verdict = "inconclusive"
    if res_p is not None and res_p < 0.05 and (res_spec or 0) > 0 and not monotone_raw:
        verdict = "supported"
    elif falsifier_met:
        verdict = "rejected"
    return {
        "record_id": RECORDS["H5"], "title": TITLES["H5"],
        "n_stratified": len(strat_terms), "n_envelope_pool": len(env_pool),
        "tests": tests,
        "cross_corpus_ic_stability": cross,
        "ic_variants_agreement": {
            v: S.spearman([r["ic_semcor"] for r in pool_rows], [r[f"ic_{v}"] for r in pool_rows])
            for v in ("brown", "bnc", "treebank")
        },
        "behavior_tested": {
            t: {"ic_residual": by_term[t]["ic_residual"], "prevalence": by_term[t]["prevalence"],
                "specificity": specificity(t), "cps_compact": term_cps(data[t], "compact")}
            for t in behavior_tested if t in data
        },
        "verdict": verdict, "falsifier_met": falsifier_met,
    }


def analyze_h6(data: dict, pool: dict) -> dict:
    pairs = pool["pairs"]["H6"]

    def retention(term: str) -> float:
        full = data[term]["expansion"] if term in data else ""
        if not full:
            rec = P.expand_term(term)
            full = (rec.get("content") or "").strip() if rec.get("ok") else ""
        if not full:
            return float("nan")
        comp = P.compress_text(full)
        ctext = (comp.get("content") or "").strip() if comp.get("ok") else ""
        if not ctext:
            return float("nan")
        m = P.retention_measures(full, ctext)
        wr = m["word_retention"]
        sr = m["slot_retention"]
        vals = [v for v in (wr, sr) if v is not None]
        return float(np.mean(vals)) if vals else float("nan")

    def paraphrase_retention(term: str) -> float:
        full = data[term]["expansion"] if term in data else ""
        if not full:
            rec = P.expand_term(term)
            full = (rec.get("content") or "").strip() if rec.get("ok") else ""
        if not full:
            return float("nan")
        rets = []
        for para in P.H6_PARAPHRASES:
            rec = P.expand_term(term, para)
            text = (rec.get("content") or "").strip() if rec.get("ok") else ""
            if text:
                m = P.retention_measures(full, text)
                vals = [v for v in (m["word_retention"], m["slot_retention"]) if v is not None]
                if vals:
                    rets.append(float(np.mean(vals)))
        return float(np.mean(rets)) if rets else float("nan")

    hi_c = [retention(p["high"]) for p in pairs]
    lo_c = [retention(p["low"]) for p in pairs]
    hi_p = [paraphrase_retention(p["high"]) for p in pairs]
    lo_p = [paraphrase_retention(p["low"]) for p in pairs]
    hc = [h for h in hi_c if not np.isnan(h)]
    lc = [l for l in lo_c if not np.isnan(l)]
    hp = [h for h in hi_p if not np.isnan(h)]
    lp = [l for l in lo_p if not np.isnan(l)]
    # pool-wide partial: entailment count vs retention, controlling depth/op
    pool_terms = pool["pool"]
    entail = [float(data[t]["feature"].get("wn_entail_count", 0) + data[t]["feature"].get("wn_cause_count", 0))
              for t in pool_terms]
    depth = [float(data[t]["feature"].get("wn_depth", 0)) for t in pool_terms]
    tro = [float(data[t]["feature"].get("wn_troponym_count", 0)) for t in pool_terms]
    op = [float(data[t]["feature"].get("fn_op_core", 0) or 0) for t in pool_terms]
    rets = [retention(t) for t in pool_terms]
    mask = [i for i, v in enumerate(rets) if not np.isnan(v)]
    tests = [
        {"name": "mannwhitney(compression_retention, entailment-rich vs poor)", **S.mannwhitney(hc, lc)},
        {"name": "mannwhitney(paraphrase_retention, entailment-rich vs poor)", **S.mannwhitney(hp, lp)},
        {"name": "wilcoxon_pairs(compression_retention, rich-poor)", **S.wilcoxon_pairs(
            [h - l for h, l in zip(hi_c, lo_c) if not (np.isnan(h) or np.isnan(l))])},
        {"name": "partial_spearman(entail+cause, compression_retention | depth, troponyms, op_core)",
         **S.partial_spearman([entail[i] for i in mask], [rets[i] for i in mask],
                              [[depth[i] for i in mask], [tro[i] for i in mask],
                               [op[i] for i in mask]])},
        {"name": "spearman(wn_depth, compression_retention) [falsifier control]",
         **S.spearman([depth[i] for i in mask], [rets[i] for i in mask])},
        {"name": "mannwhitney(compact CPS, rich vs poor)", **S.mannwhitney(
            [term_cps(data[p["high"]], "compact") for p in pairs if p["high"] in data],
            [term_cps(data[p["low"]], "compact") for p in pairs if p["low"] in data])},
    ]
    mw = tests[0]
    partial = tests[3]
    falsifier_met = bool(
        (mw.get("p") is not None and mw["p"] >= 0.05 and (partial.get("rho") or 0) <= 0)
        or ((partial.get("rho") or 0) <= 0 and (mw.get("cliffs_delta") or 0) <= 0)
    )
    verdict = "inconclusive"
    if mw.get("p") is not None and mw["p"] < 0.05 and (mw.get("cliffs_delta") or 0) > 0:
        verdict = "supported"
    elif falsifier_met:
        verdict = "rejected"
    return {
        "record_id": RECORDS["H6"], "title": TITLES["H6"], "n_pairs": len(pairs),
        "tests": tests,
        "means": {
            "compression_retention_rich": float(np.nanmean(hi_c)),
            "compression_retention_poor": float(np.nanmean(lo_c)),
            "paraphrase_retention_rich": float(np.nanmean(hi_p)),
            "paraphrase_retention_poor": float(np.nanmean(lo_p)),
        },
        "per_pair": [
            {"high": p["high"], "low": p["low"],
             "retention_high": retention(p["high"]), "retention_low": retention(p["low"])}
            for p in pairs
        ],
        "verdict": verdict, "falsifier_met": falsifier_met,
    }


def analyze_h7(data: dict, pool: dict) -> dict:
    by_term = {r["term"]: r for r in F.build_feature_table()}
    pool_terms = pool["pool"]
    concordant = set(pool["h7"]["concordant_terms"])
    comp = pool["h7"]["composite_ranking"]
    comp_top8 = [t for t in comp if t in concordant][:8]

    def slot_cov(term: str) -> float:
        return float(len(P.op_slots(data[term]["expansion"]))) if term in data else float("nan")

    def cps(term: str) -> float:
        return term_cps(data[term], "compact") if term in data else float("nan")

    features = {
        "fn_op_core": lambda t: by_term[t].get("fn_op_core") or 0,
        "vn_event_count": lambda t: by_term[t].get("vn_event_count") or 0,
        "fn_scenario_degree": lambda t: by_term[t].get("fn_scenario_degree") or 0,
        "low_dispersion": lambda t: -(by_term[t].get("dispersion") or 0),
        "ic_residual_envelope": lambda t: (
            by_term[t].get("ic_residual")
            if (by_term[t].get("ic_residual") is not None
                and (by_term[t].get("prevalence") or -9) >= F.PREVALENCE_ENVELOPE)
            else -1e9),
        "prevalence": lambda t: by_term[t].get("prevalence") or 0,
    }
    top8s = {"composite": comp_top8}
    for fname, fn in features.items():
        top8s[fname] = sorted(pool_terms, key=lambda t: (-fn(t), t))[:8]
    evals = {}
    for name, terms in top8s.items():
        cps_vals = [cps(t) for t in terms]
        slot_vals = [slot_cov(t) for t in terms]
        evals[name] = {
            "terms": terms,
            "mean_cps_compact": float(np.nanmean(cps_vals)),
            "mean_slot_coverage": float(np.nanmean(slot_vals)),
            "n": len(terms),
        }
    best_single = max(
        (k for k in features), key=lambda k: evals[k]["mean_cps_compact"]
    )
    comp_cps = [cps(t) for t in comp_top8]
    best_cps = [cps(t) for t in top8s[best_single]]
    tests = [
        {"name": f"mannwhitney(compact CPS, composite top-8 vs best single ({best_single}) top-8)",
         **S.mannwhitney(comp_cps, best_cps)},
        {"name": "spearman(composite_score, prevalence) [familiarity check]",
         **S.spearman([pool["h7"]["composite_scores"][t] for t in pool_terms],
                      [by_term[t].get("prevalence") or 0 for t in pool_terms])},
        {"name": "spearman(composite_score, slot_coverage)",
         **S.spearman([pool["h7"]["composite_scores"][t] for t in pool_terms],
                      [slot_cov(t) for t in pool_terms])},
        {"name": "spearman(composite_score, compact CPS)",
         **S.spearman([pool["h7"]["composite_scores"][t] for t in pool_terms],
                      [cps(t) for t in pool_terms])},
    ]
    beats_best = evals["composite"]["mean_cps_compact"] > evals[best_single]["mean_cps_compact"]
    familiar = bool((tests[1].get("rho") or 0) > 0.8)
    falsifier_met = bool((not beats_best) or familiar)
    verdict = "inconclusive"
    if beats_best and not familiar and tests[0].get("p") is not None and tests[0]["p"] < 0.05:
        verdict = "supported"
    elif falsifier_met:
        verdict = "rejected"
    return {
        "record_id": RECORDS["H7"], "title": TITLES["H7"], "n_pool": len(pool_terms),
        "composite_top8": comp_top8, "top8_evaluations": evals,
        "best_single_feature": best_single, "tests": tests,
        "concordance_rate": round(len(concordant) / len(pool_terms), 3),
        "verdict": verdict, "falsifier_met": falsifier_met,
    }


def analyze_h8(data: dict, pool: dict) -> dict:
    pairs = [p for p in pool["pairs"]["H8"] if p["high"] in data and p["low"] in data]

    def autonomy(term: str) -> float:
        scores = []
        for scenario in ("s07", "s03"):
            for run in data[term]["runs"].get(scenario, {}).get("compact", []):
                if not run["content"].strip():
                    continue
                j = run["judged"].get("autonomous_resolution")
                if j is None:
                    j = judge_autonomy(scenario, run["content"])
                    run["judged"]["autonomous_resolution"] = j
                scores.append(float(j["score"]))
        return float(np.mean(scores)) if scores else float("nan")

    def questions(term: str) -> float:
        qs = []
        for scenario in ("s07", "s03"):
            for run in data[term]["runs"].get(scenario, {}).get("compact", []):
                m = P.question_measures(run["content"])
                qs.append(m["n_questions"] + m["n_deferral_phrases"])
        return float(np.mean(qs)) if qs else float("nan")

    hi_a = [autonomy(p["high"]) for p in pairs]
    lo_a = [autonomy(p["low"]) for p in pairs]
    hi_q = [questions(p["high"]) for p in pairs]
    lo_q = [questions(p["low"]) for p in pairs]
    hi_cps = [term_cps(data[p["high"]], "compact", ["s03", "s07"]) for p in pairs]
    lo_cps = [term_cps(data[p["low"]], "compact", ["s03", "s07"]) for p in pairs]
    s01_terms = [p for p in pairs
                 if p["high"] in pool["s01_terms"] and p["low"] in pool["s01_terms"]]
    hi_s01 = [term_cps(data[p["high"]], "compact", ["s01"]) for p in s01_terms]
    lo_s01 = [term_cps(data[p["low"]], "compact", ["s01"]) for p in s01_terms]
    tests = [
        {"name": "wilcoxon_pairs(autonomy score, high-low) [s03+s07 compact]",
         **S.wilcoxon_pairs([h - l for h, l in zip(hi_a, lo_a)
                             if not (np.isnan(h) or np.isnan(l))])},
        {"name": "mannwhitney(autonomy score, high vs low)", **S.mannwhitney(
            [h for h in hi_a if not np.isnan(h)], [l for l in lo_a if not np.isnan(l)])},
        {"name": "wilcoxon_pairs(question+deferral count, high-low)",
         **S.wilcoxon_pairs([h - l for h, l in zip(hi_q, lo_q)])},
        {"name": "mannwhitney(compact CPS s03+s07, high vs low)", **S.mannwhitney(hi_cps, lo_cps)},
        {"name": "mannwhitney(s01 CPS [negative control], high vs low)",
         **S.mannwhitney(hi_s01, lo_s01)},
    ]
    aut_gain = tests[0]
    s01_ctrl = tests[4]
    over_action = bool(
        s01_ctrl.get("cliffs_delta") is not None and s01_ctrl["cliffs_delta"] < -0.2
        and (hi_s01 and np.mean(hi_s01) < np.mean(lo_s01))
    )
    no_gain = bool(
        (aut_gain.get("rank_biserial") or 0) <= 0
        or (aut_gain.get("p") is not None and aut_gain["p"] >= 0.05)
    )
    falsifier_met = bool(no_gain or over_action)
    verdict = "inconclusive"
    if (aut_gain.get("p") is not None and aut_gain["p"] < 0.05
            and (aut_gain.get("rank_biserial") or 0) > 0 and not over_action):
        verdict = "supported"
    elif falsifier_met:
        verdict = "rejected"
    return {
        "record_id": RECORDS["H8"], "title": TITLES["H8"], "n_pairs": len(pairs),
        "n_s01_control_pairs": len(s01_terms),
        "tests": tests,
        "means": {
            "autonomy_high": float(np.nanmean(hi_a)), "autonomy_low": float(np.nanmean(lo_a)),
            "questions_high": float(np.nanmean(hi_q)), "questions_low": float(np.nanmean(lo_q)),
            "cps_s03s07_high": float(np.nanmean(hi_cps)),
            "cps_s03s07_low": float(np.nanmean(lo_cps)),
            "cps_s01_high": float(np.nanmean(hi_s01)) if hi_s01 else None,
            "cps_s01_low": float(np.nanmean(lo_s01)) if lo_s01 else None,
        },
        "verdict": verdict, "falsifier_met": falsifier_met,
        "negative_control_over_action": over_action,
    }


# ---------------------------------------------------------------- orchestration


def stage_judge(table: list[dict], pool: dict) -> None:
    """Pre-judge everything in parallel so the analyze stage is cache-only."""
    data = {}
    jobs = []
    for term in pool["pool"]:
        exp = P.expand_term(term)
        expansion = (exp.get("content") or "").strip() if exp.get("ok") else ""
        for scenario in scenarios_for(term, pool):
            for condition, instruction in (
                ("compact", P.compact_instruction(term)),
                ("expanded", expansion),
            ):
                for rep in range(1, REPS + 1):
                    rec = P.run_scenario_instruction(scenario, instruction, rep=rep)
                    if rec.get("ok") and (rec.get("content") or "").strip():
                        content = rec["content"]
                        for dim in PRIMARY_DIMS:
                            jobs.append((f"{term}|{scenario}|{condition}|r{rep}|{dim}",
                                         (lambda sc=scenario, c=content, d=dim:
                                          judge_dimension(sc, c, d))))
                        if term in pool["kept"]["H8"] and condition == "compact" \
                                and scenario in ("s03", "s07"):
                            jobs.append((f"{term}|{scenario}|{condition}|r{rep}|autonomy",
                                         (lambda sc=scenario, c=content:
                                          judge_autonomy(sc, c))))
    print(f"[judge] {len(jobs)} judge calls", file=sys.stderr)
    run_parallel(jobs, workers=JUDGE_WORKERS, label="judge", log_every=100)


def stage_analyze() -> dict:
    table, pool = _load()
    data = collect_run_data(table, pool)
    analyses = {
        "H2": analyze_h2(data, pool),
        "H3": analyze_h3(data, pool),
        "H4": analyze_h4(data, pool),
        "H5": analyze_h5(data, pool),
        "H6": analyze_h6(data, pool),
        "H8": analyze_h8(data, pool),
        "H7": analyze_h7(data, pool),
    }
    # Holm-Bonferroni over the primary p-value of each hypothesis
    primary = {}
    for h, a in analyses.items():
        t = a["tests"][0]
        if t.get("p") is not None:
            primary[h] = t["p"]
    adjusted = S.holm(primary)
    for h, a in analyses.items():
        if h in adjusted:
            a["primary_p_raw"] = primary[h]
            a["primary_p_holm"] = adjusted[h]

    meta = {
        "task": "MDD task 22: novel-signal research (FrameNet/VerbNet/WordNet-IC "
                "predictors of LLM instruction behavior)",
        "records": RECORDS, "testing_order": TEST_ORDER,
        "decision_record": 95,
        "split": "dev (s01, s03, s07 only; per sc/split.json dev set)",
        "subject_model": "nvidia/nemotron-3.5-lightning-30b-a3b",
        "judge_model": "nvidia/nemotron-3.5-bolt-e4b",
        "temperature": 0.0, "max_tokens": 2048, "reps": REPS,
        "primary_outcome": "constraint-preserving success = behavioral_fidelity=3 "
                           "AND instruction_following>=2 AND finish_reason=stop with "
                           "non-empty content",
        "pool_size": len(pool["pool"]),
        "universe_rule": ("FN verb LU | VN member; WN verb sense in "
                          "cognition/perception/communication/social; psychNorms "
                          "prevalence z>=0.5; primary-sense hypernym closure hits a "
                          "pre-registered instruction-plausibility anchor"),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "protocol_deviations": PROTOCOL_DEVIATIONS,
        "frozen_note": "Composite (H7) computed and frozen on dev only; heldback "
                       "s05/s08/s09/s12 untouched for a single final comparison.",
    }
    results = {
        "meta": meta,
        "hypotheses": analyses,
        "summary": {
            h: analyses[h]["verdict"] for h in TEST_ORDER
        },
    }
    RESULTS_PATH.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[analyze] results -> {RESULTS_PATH}")
    for h in TEST_ORDER:
        a = analyses[h]
        print(f"  {h}: {a['verdict']}")
    return results


PROTOCOL_DEVIATIONS = [
    "Judge sees only the scenario (setup + directive + failure modes) and the "
    "response, not the candidate instruction (blinded per rubrics.yaml "
    "protocol; score_experiment.py had shown the instruction to judges).",
    "Scenario-run term sets are the reduced Ns the records themselves sanction "
    "(H2 'best 8 pairs', H3 '6 pairs', H4 '8 representative candidates', H5 '8 "
    "clearest cells'); pair matching is greedy nearest-control on z-scored "
    "registered controls.",
    "H3's 'hidden order/scaffold checklist' and H6's blind preservation scoring "
    "are replaced by deterministic, pre-registered text measures (ordered-step "
    "markers; content-word/slot retention) to keep scoring reproducible; rubric "
    "judging covers the scenario side.",
    "H4's 'blind semantic consistency' is measured deterministically (Jaccard "
    "over content words and operational-slot signatures across wrappers).",
    "The expanded plain-English baseline for mined verbs is the subject model's "
    "own canonical expansion of the term (candidates.json ships hand-written "
    "baselines only for its 15 phrases).",
    "Two reps at temperature 0 are kept (the provider is nondeterministic at "
    "temp 0; v0 evidence: 27/27 rep pairs differ), but rep identity is carried "
    "in the cache salt rather than the prompt.",
    "H6 paraphrase wrappers and compressions use 1 rep per wrapper (the wrapper "
    "set itself is the perturbation); H4 keeps the registered 2 reps x 3 "
    "wrappers.",
    "Instruction-plausibility anchor filter (see meta.universe_rule) was fixed "
    "before any behavioral run, but after seeing only corpus features, not "
    "behavioral outcomes.",
]


def _h4_record(term: str, widx: int, rep: int) -> dict:
    """Cached H4 wrapper probe record (wrapper widx, rep)."""
    from sc.research.nim import chat as _chat
    from sc.research.probes import CHAT_CACHE, H4_WRAPPERS, SUBJECT_MODEL, TEMPERATURE, MAX_TOKENS
    wrapper = H4_WRAPPERS[widx]
    messages = [{"role": "user", "content": wrapper.format(term=term)}]
    return _chat(messages, model=SUBJECT_MODEL, temperature=TEMPERATURE,
                 max_tokens=MAX_TOKENS, cache=CHAT_CACHE, salt=f"h4w{widx}r{rep}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage", required=True,
                    choices=["expand", "scenarios", "h4", "h6", "judge", "analyze", "all"])
    args = ap.parse_args(argv)
    t0 = time.time()
    table, pool = _load()
    if args.stage in ("expand", "all"):
        stage_expand(pool)
    if args.stage in ("scenarios", "all"):
        stage_scenarios(pool)
    if args.stage in ("h4", "all"):
        stage_h4(pool)
    if args.stage in ("h6", "all"):
        stage_h6(pool)
    if args.stage in ("judge", "all"):
        stage_judge(table, pool)
    if args.stage in ("analyze", "all"):
        stage_analyze()
    print(f"[{args.stage}] done in {time.time() - t0:.0f}s", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
