"""Corpus feature mining for hypotheses H2-H8 (MDD records 88-94).

Everything in this module is deterministic and LLM-free: features are mined
only from the staged corpora in sc/corpora/ (FrameNet 1.7 XML, VerbNet 3.3
XML, WordNet 3.0, WordNet-IC, psychNorms), per the pre-registered protocol
("mine features only from sc/corpora").

Outputs (written to sc/research/cache/):
  feature_table.json — per-term features for the mined verb universe
  pool.json           — the shared term pool + per-hypothesis matched pairs

Feature definitions (pre-registered, see records 88-94):
  H2  fn_op_core     weighted count of operational frame elements
                     (Goal/Means/Instrument/Method/Standard/Evidence/Result/
                      Purpose/Medium; Core=1.0, Core-Unexpressed=0.75,
                      Peripheral=0.25, Extra-Thematic=0.1) of the lemma's
                     strongest FN verb frame; controls fn_total_fe, fn_lu_count
  H3  fn_scenario_degree  # Subframe/Precedes relations touching any of the
                     lemma's FN frames (Inherits/Uses/See_also excluded)
  H4  dispersion     distinct FN frames + distinct VN classes of the lemma
                     (cross-resource sense branching); control wn_senses
  H5  ic_*           IC = -ln P(concept) of the primary verb synset, per
                     corpus (semcor/brown/bnc/treebank, add1; brown also
                     Resnik); synsets unobserved in a corpus yield no value
                     for that variant; ic_residual = OLS residual of ic_mean
                     on log-frequency + WordNet depth; envelope = prevalence
  H6  wn_entail_count / wn_cause_count  primary-synset entailments/causes;
                     controls wn_depth, troponyms
  H7  composite      pre-registered rank sum (built below, frozen before use)
  H8  h8_structure   VN Agent/Causer with +animate/+organization selectional
                     restriction AND instrument/source roles (VN) or core
                     Instrument/Medium/Means FEs (FN)

Universe rule (pre-registered): single ASCII-word verb lemma present in the
FrameNet verb LU index or VerbNet member list, with >= 1 WordNet verb synset
whose lexicographer file is cognition/perception/communication/social (the
SC procedure vocabulary domain), and psychNorms prevalence z >= 0.5. No
prevalence ranking is applied, so the full familiarity range is retained.
"""

from __future__ import annotations

import csv
from typing import Any
import io
import json
import math
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import nltk
import numpy as np

RESEARCH_DIR = Path(__file__).resolve().parent
SC_DIR = RESEARCH_DIR.parent
CORPORA = SC_DIR / "corpora"
CACHE_DIR = RESEARCH_DIR / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

TABLE_PATH = CACHE_DIR / "feature_table.json"
POOL_PATH = CACHE_DIR / "pool.json"

# ---------------------------------------------------------------- pre-registration

OPERATIONAL_FES = {
    "goal", "means", "instrument", "method", "standard", "evidence",
    "result", "purpose", "medium",
}
CORETYPE_WEIGHT = {"Core": 1.0, "Core-Unexpressed": 0.75, "Peripheral": 0.25, "Extra-Thematic": 0.1}

SCENARIO_RELATION_TYPES = {"Subframe", "Precedes"}

PREVALENCE_ENVELOPE = 1.0  # H5 familiarity envelope (z; ~84% of people know it)

VN_AGENT_ROLES = {"Agent", "Causer"}
VN_ANIMATE_RESTR = {"animate", "organization"}
VN_ARTIFACT_ROLES = {"Instrument", "Location", "Source", "Goal"}
FN_AGENT_FES = {"Agent", "Cognizer", "Inspector"}
FN_ARTIFACT_FES = {"Instrument", "Medium", "Means"}

DOMAIN_LEXNAMES = {
    "verb.cognition", "verb.perception", "verb.communication", "verb.social",
}
WORD_RE = re.compile(r"^[a-z]{3,14}$")

# Instruction-plausibility anchors (pre-registered): a term enters the
# universe only if the hypernym closure of its primary WordNet sense contains
# one of these synsets — i.e. the verb denotes an epistemic / investigative /
# communicative action that can plausibly serve as a one-word directive to an
# AI assistant. This is a domain definition, chosen before any behavioral
# data was collected, not an outcome-driven filter.
PLAUSIBILITY_ANCHORS = [
    "analyze.v.01", "investigate.v.01", "examine.v.01", "inspect.v.01",
    "think.v.01", "compare.v.01", "check.v.01", "search.v.01", "learn.v.01",
    "decide.v.01", "understand.v.01",
    "communicate.v.02", "express.v.01", "question.v.01",
    "evaluate.v.01", "verify.v.01", "determine.v.01", "reason.v.01",
    "consider.v.01", "believe.v.01", "know.v.01", "examine.v.02",
    "see.v.05", "conjecture.v.01", "expect.v.01", "measure.v.01",
]  # look.v.01 / talk.v.02 deliberately excluded: bare sound/look verbs
   # (gaze, coo, bellow, ...) are not plausible assistant directives

IC_VARIANTS = ["semcor", "brown", "bnc", "treebank"]
IC_FILES = {k: f"ic-{k}-add1.dat" for k in IC_VARIANTS}
IC_MAX_PLAUSIBLE = 25.0  # beyond this, treat the synset as unobserved artifact

POOL_CAP = 60
# minimum scenario-run terms guaranteed per hypothesis (records 88-94, the
# reduced Ns those records themselves sanction: H2 "best 8 pairs" -> 12+,
# H3 "6 pairs" -> 10, H4 "8 representative candidates" -> 6, H5 "8 clearest
# cells", H6 pairs -> 8, H8 "10 pairs" -> 16)
POOL_MIN = {"H2": 12, "H8": 16, "H5": 8, "H3": 8, "H6": 8, "H4": 6}
POOL_TARGET = {"H2": 16, "H8": 20, "H5": 8, "H3": 12, "H6": 10, "H4": 6}

# ---------------------------------------------------------------- loaders


class PsychNorms:
    """Word-level norms from the psychNorms metabase (staged zip)."""

    _instance = None

    def __init__(self) -> None:
        self.rows: dict[str, dict] = {}
        zpath = CORPORA / "psychnorms" / "psychNorms.zip"
        with zipfile.ZipFile(zpath) as z:
            with z.open("psychNorms.csv") as f:
                for row in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8")):
                    self.rows[row["word"]] = row

    @classmethod
    def get(cls) -> "PsychNorms":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def num(self, word: str, col: str) -> float | None:
        row = self.rows.get(word)
        if not row:
            return None
        v = row.get(col)
        if v is None or v == "":
            return None
        try:
            return float(v)
        except ValueError:
            return None


class VerbNet:
    """VerbNet 3.3 index: member -> classes, class -> roles/frames/semantics."""

    _instance = None

    def __init__(self) -> None:
        self.by_member: dict[str, list[dict]] = {}
        self._classes: dict[str, dict] = {}
        vndir = CORPORA / "verbnet3"
        for xmlfile in sorted(vndir.glob("*.xml")):
            root = ET.parse(xmlfile).getroot()
            self._parse_class(root, parent=None)

    def _parse_class(self, node: ET.Element, parent: str | None) -> None:
        cid = node.get("ID")
        info = {
            "id": cid,
            "parent": parent,
            "members": [],
            "themroles": [],
            "syntax_roles": set(),
            "preds": set(),
        }
        for child in node:
            if child.tag == "MEMBERS":
                for m in child.findall("MEMBER"):
                    wn = (m.get("wn") or "").split()
                    info["members"].append((m.get("name"), wn))
            elif child.tag == "THEMROLES":
                for tr in child.findall("THEMROLE"):
                    restrs = []
                    for sel in tr.findall("SELRESTRS/SELRESTR"):
                        restrs.append((sel.get("Value"), sel.get("type")))
                    info["themroles"].append((tr.get("type"), restrs))
            elif child.tag == "FRAMES":
                for fr in child.findall("FRAME"):
                    for np in fr.findall("SYNTAX//NP"):
                        if np.get("value"):
                            info["syntax_roles"].add(np.get("value"))
                    for pred in fr.findall("SEMANTICS/PRED"):
                        info["preds"].add(pred.get("value"))
            elif child.tag == "VNCLASS":
                self._parse_class(child, parent=cid)
                sub = self._classes.get(child.get("ID"), {})
                info["members"].extend(sub.get("members", []))
        self._classes[cid] = info
        for name, wn in info["members"]:
            self.by_member.setdefault(name, []).append(info)

    @classmethod
    def get(cls) -> "VerbNet":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def classes_of(self, lemma: str) -> list[dict]:
        return self.by_member.get(lemma, [])

    def closure(self, cls: dict) -> list[dict]:
        out = [cls]
        p = cls.get("parent")
        while p and p in self._classes:
            out.append(self._classes[p])
            p = self._classes[p].get("parent")
        return out


class FrameNetIndex:
    """FrameNet 1.7 index parsed straight from the staged XML."""

    _instance = None
    NS = "{http://framenet.icsi.berkeley.edu}"

    def __init__(self) -> None:
        self.lus: dict[str, list[tuple[str, str]]] = {}
        lu_index = ET.parse(CORPORA / "framenet_v17" / "luIndex.xml").getroot()
        for lu in lu_index.iter(f"{self.NS}lu"):
            name = lu.get("name") or ""
            if "." not in name:
                continue
            lemma, pos = name.rsplit(".", 1)
            if pos == "v":
                self.lus.setdefault(lemma.lower(), []).append((name, lu.get("frameName")))
        self.relations: dict[str, dict[str, int]] = {}
        fr = ET.parse(CORPORA / "framenet_v17" / "frRelation.xml").getroot()
        for frt in fr.iter(f"{self.NS}frameRelationType"):
            rtype = frt.get("name")
            for rel in frt.iter(f"{self.NS}frameRelation"):
                for fname in (rel.get("subFrameName"), rel.get("superFrameName")):
                    if fname:
                        self.relations.setdefault(fname, {}).setdefault(rtype, 0)
                        self.relations[fname][rtype] += 1
        self._frame_cache: dict[str, dict] = {}

    @classmethod
    def get(cls) -> "FrameNetIndex":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def frames_of(self, lemma: str) -> list[str]:
        return sorted({frame for _, frame in self.lus.get(lemma, [])})

    def lu_count(self, lemma: str) -> int:
        return len(self.lus.get(lemma, []))

    def frame(self, name: str) -> dict:
        """Frame dict {total_fe, op_core, agent_core, artifact_core}."""
        if name in self._frame_cache:
            return self._frame_cache[name]
        path = CORPORA / "framenet_v17" / "frame" / f"{name}.xml"
        info = {"total_fe": 0, "op_core": 0.0, "agent_core": 0, "artifact_core": 0}
        if path.exists():
            root = ET.parse(path).getroot()
            for fe in root.iter(f"{self.NS}FE"):
                fname, core = fe.get("name"), fe.get("coreType")
                info["total_fe"] += 1
                w = CORETYPE_WEIGHT.get(core, 0.1)
                if fname and fname.lower() in OPERATIONAL_FES:
                    info["op_core"] += w
                if core == "Core":
                    if fname in FN_AGENT_FES:
                        info["agent_core"] += 1
                    if fname in FN_ARTIFACT_FES:
                        info["artifact_core"] += 1
        self._frame_cache[name] = info
        return info

    def scenario_degree(self, frame_name: str) -> int:
        rels = self.relations.get(frame_name, {})
        return sum(n for t, n in rels.items() if t in SCENARIO_RELATION_TYPES)


_IC_CACHE: dict[str, tuple[dict, Any]] = {}


def _ic_lookup(variant: str, synset) -> float | None:
    if variant not in _IC_CACHE:
        from nltk.corpus import wordnet_ic
        from nltk.corpus.reader.wordnet import information_content

        icdict = wordnet_ic.ic(IC_FILES[variant])
        _IC_CACHE[variant] = (icdict, information_content)
    icdict, ic_fn = _IC_CACHE[variant]
    try:
        v = float(ic_fn(synset, icdict))
    except Exception:
        return None
    if not math.isfinite(v) or v > IC_MAX_PLAUSIBLE:
        return None  # synset unobserved in this corpus (NLTK returns _INF)
    return v


# ---------------------------------------------------------------- feature computation


def compute_features(term: str) -> dict:
    """All corpus features for one verb lemma."""
    from nltk.corpus import wordnet as wn

    row: dict = {"term": term}

    syns = wn.synsets(term, pos=wn.VERB)
    primary = syns[0] if syns else None
    row["wn_senses"] = len(syns)
    row["wn_primary"] = primary.name() if primary else None
    row["wn_lexdomain"] = primary.lexname() if primary else None
    row["wn_depth"] = primary.max_depth() if primary else 0
    row["wn_entail_count"] = len(primary.entailments()) if primary else 0
    row["wn_cause_count"] = len(primary.causes()) if primary else 0
    row["wn_troponym_count"] = len(primary.hyponyms()) if primary else 0
    row["wn_alsosee_count"] = len(primary.also_sees()) if primary else 0
    sense_keys = set()
    for s in syns:
        for lem in s.lemmas():
            if lem.name().lower() == term:
                sense_keys.add(re.sub(r"::+$", "", lem.key()))

    # WordNet information content (H5)
    if primary is not None:
        ic_vals = {v: _ic_lookup(v, primary) for v in IC_VARIANTS}
        row.update({f"ic_{k}": v for k, v in ic_vals.items()})
        vals = [v for v in ic_vals.values() if v is not None]
        row["ic_mean"] = float(np.mean(vals)) if vals else None
        row["ic_n_corpora"] = len(vals)
    else:
        for variant in IC_VARIANTS:
            row[f"ic_{variant}"] = None
        row["ic_mean"] = None
        row["ic_n_corpora"] = 0

    # FrameNet (H2, H3, H8)
    fni = FrameNetIndex.get()
    frames = fni.frames_of(term)
    row["fn_lu_count"] = fni.lu_count(term)
    row["fn_frame_count"] = len(frames)
    if frames:
        finfos = {f: fni.frame(f) for f in frames}
        best = max(frames, key=lambda f: (finfos[f]["op_core"], f))
        row["fn_primary_frame"] = best
        row["fn_op_core"] = finfos[best]["op_core"]
        row["fn_total_fe"] = finfos[best]["total_fe"]
        row["fn_agent_core"] = finfos[best]["agent_core"]
        row["fn_artifact_core"] = finfos[best]["artifact_core"]
        row["fn_scenario_degree"] = max(fni.scenario_degree(f) for f in frames)
    else:
        row["fn_primary_frame"] = None
        row["fn_op_core"] = None
        row["fn_total_fe"] = None
        row["fn_agent_core"] = 0
        row["fn_artifact_core"] = 0
        row["fn_scenario_degree"] = 0
    row["fn_in_scenario"] = row["fn_scenario_degree"] > 0

    # VerbNet (H1 control, H4, H8)
    vn = VerbNet.get()
    classes = vn.classes_of(term)
    verified = 0
    for cls in classes:
        member_keys = {re.sub(r"::+$", "", sk) for _, wns in cls["members"] for sk in wns if wns}
        if member_keys & sense_keys:
            verified += 1
    row["vn_class_count"] = len(classes)
    row["vn_class_verified"] = verified
    if classes:
        closure = {id(c): c for cls in classes for c in vn.closure(cls)}
        all_roles = [r for c in closure.values() for r in c["themroles"]]
        row["vn_event_count"] = len({p for c in closure.values() for p in c["preds"]})
        row["vn_agent_role"] = any(t in VN_AGENT_ROLES for t, _ in all_roles)
        row["vn_agent_animate"] = any(
            t in VN_AGENT_ROLES and any(v == "+" and rt in VN_ANIMATE_RESTR for v, rt in restrs)
            for t, restrs in all_roles
        )
        row["vn_artifact_roles"] = len({t for t, _ in all_roles if t in VN_ARTIFACT_ROLES})
        row["vn_syntax_roles"] = len({r for c in closure.values() for r in c["syntax_roles"]})
    else:
        row["vn_event_count"] = 0
        row["vn_agent_role"] = False
        row["vn_agent_animate"] = False
        row["vn_artifact_roles"] = 0
        row["vn_syntax_roles"] = 0

    # cross-resource sense dispersion (H4)
    row["dispersion"] = row["fn_frame_count"] + row["vn_class_count"]

    # psychNorms (H5 envelope + controls)
    norms = PsychNorms.get()
    row["prevalence"] = norms.num(term, "prevalence_brysbaert")
    row["frequency"] = norms.num(term, "frequency_subtlexus")
    row["familiarity"] = norms.num(term, "familiarity_brysbaert")
    row["concreteness"] = norms.num(term, "concreteness_brysbaert")
    row["aoa"] = norms.num(term, "aoa_kuperman")

    # H8 agent+artifact structure (record 94)
    row["h8_structure"] = bool(
        row["vn_agent_animate"]
        and (row["vn_artifact_roles"] > 0 or row["fn_artifact_core"] > 0)
        and (row["fn_agent_core"] > 0 or row["vn_agent_role"])
    )
    return row


# ---------------------------------------------------------------- universe + table


def _plausible(primary) -> bool:
    """Primary-sense hypernym closure contains an instruction-plausibility anchor."""
    from nltk.corpus import wordnet as wn

    anchors = getattr(_plausible, "_anchors", None)
    if anchors is None:
        anchors = set()
        for name in PLAUSIBILITY_ANCHORS:
            try:
                anchors.add(wn.synset(name))
            except Exception:
                continue
        _plausible._anchors = anchors
    closure = {primary}
    for path in primary.hypernym_paths():
        closure.update(path)
    return bool(closure & anchors)


def build_universe() -> list[str]:
    from nltk.corpus import wordnet as wn

    norms = PsychNorms.get()
    fni = FrameNetIndex.get()
    vn = VerbNet.get()
    terms: list[str] = []
    for term in sorted(set(fni.lus.keys()) | set(vn.by_member.keys())):
        if not WORD_RE.match(term):
            continue
        syns = wn.synsets(term, pos=wn.VERB)
        if not syns or not any(s.lexname() in DOMAIN_LEXNAMES for s in syns):
            continue
        if not _plausible(syns[0]):
            continue
        prev = norms.num(term, "prevalence_brysbaert")
        if prev is None or prev < 0.5:
            continue
        terms.append(term)
    return terms


def build_feature_table(force: bool = False) -> list[dict]:
    if TABLE_PATH.exists() and not force:
        return json.loads(TABLE_PATH.read_text(encoding="utf-8"))
    nltk.data.path.insert(0, str(SC_DIR))
    universe = build_universe()
    print(f"universe: {len(universe)} terms", flush=True)
    table = []
    for i, term in enumerate(universe):
        table.append(compute_features(term))
        if (i + 1) % 250 == 0:
            print(f"  features {i+1}/{len(universe)}", flush=True)
    rows = [r for r in table if r["ic_mean"] is not None and r["frequency"] is not None]
    X = np.array([[1.0, r["frequency"], r["wn_depth"]] for r in rows])
    y = np.array([r["ic_mean"] for r in rows])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    for r in table:
        r["ic_residual"] = (
            r["ic_mean"] - float(beta[0] + beta[1] * r["frequency"] + beta[2] * r["wn_depth"])
            if r["ic_mean"] is not None and r["frequency"] is not None
            else None
        )
    TABLE_PATH.write_text(json.dumps(table, ensure_ascii=False, indent=1), encoding="utf-8")
    return table


# ---------------------------------------------------------------- pair matching


def _zvals(values: list[float]) -> list[float]:
    arr = np.array(values, dtype=float)
    sd = arr.std()
    if sd == 0:
        return [0.0] * len(arr)
    return list((arr - arr.mean()) / sd)


def _col(rows: list[dict], key: str, default: float = 0.0) -> list[float]:
    return [default if r.get(key) is None else float(r[key]) for r in rows]


def match_pairs(
    high: list[dict],
    low: list[dict],
    controls: list[str],
    n_pairs: int,
    prefer_shared_frame: bool = False,
) -> list[dict]:
    """Greedy nearest-control matching: high vs low on z-scored controls.

    High/low groups must be disjoint; shared-frame preference (H2: "within
    the same parent frame where possible") subtracts 0.5 from the distance of
    pairs whose terms share any FrameNet frame.
    """
    high_terms = {r["term"] for r in high}
    low_terms = {r["term"] for r in low}
    assert not (high_terms & low_terms), "high/low groups must be disjoint"
    pool_rows = [r for r in high + low]
    zmap: dict[str, dict] = {}
    for c in controls:
        zs = _zvals(_col(pool_rows, c))
        for r, z in zip(pool_rows, zs):
            zmap.setdefault(r["term"], {})[c] = z

    fni = FrameNetIndex.get() if prefer_shared_frame else None
    shared: dict[tuple[str, str], bool] = {}
    if fni is not None:
        frames_by_term = {r["term"]: set(fni.frames_of(r["term"])) for r in pool_rows}
        for h in high:
            for l in low:
                shared[(h["term"], l["term"])] = bool(
                    frames_by_term[h["term"]] & frames_by_term[l["term"]]
                )

    combos = []
    for h in high:
        for l in low:
            dist = sum((zmap[h["term"]][c] - zmap[l["term"]][c]) ** 2 for c in controls) ** 0.5
            if shared.get((h["term"], l["term"])):
                dist -= 0.5
            combos.append((dist, h["term"], l["term"]))
    combos.sort()
    used: set[str] = set()
    pairs = []
    for dist, ht, lt in combos:
        if ht in used or lt in used:
            continue
        used.update((ht, lt))
        pairs.append({
            "high": ht, "low": lt, "control_distance": round(dist, 3), "controls": controls,
        })
        if len(pairs) >= n_pairs:
            break
    return pairs


def _eligible(table: list[dict], pred) -> list[dict]:
    return [r for r in table if pred(r)]


def build_pairs(table: list[dict]) -> dict[str, list[dict]]:
    """Matched pairs per hypothesis (pre-registered group definitions)."""
    by_term = {r["term"]: r for r in table}

    # H2 (record 88): high operational-core vs high-total-FE/low-op-core.
    elig = _eligible(table, lambda r: r["fn_op_core"] is not None)
    op_vals = sorted(r["fn_op_core"] for r in elig)
    fe_vals = sorted(r["fn_total_fe"] for r in elig)
    op_hi = op_vals[int(0.75 * len(op_vals))]
    op_lo = op_vals[int(0.25 * len(op_vals))]
    fe_hi = fe_vals[int(0.75 * len(fe_vals))]
    high_group = sorted(
        [r for r in elig if r["fn_op_core"] >= op_hi and r["fn_op_core"] > 0],
        key=lambda r: -r["fn_op_core"],
    )[:25]
    low_group = sorted(
        [r for r in elig if r["fn_op_core"] <= op_lo and r["fn_total_fe"] >= fe_hi],
        key=lambda r: -r["fn_total_fe"],
    )[:25]
    low_names = {r["term"] for r in low_group}
    high_group = [r for r in high_group if r["term"] not in low_names]
    pairs_h2 = match_pairs(
        high_group, low_group, ["ic_mean", "frequency", "wn_senses"], 10, prefer_shared_frame=True
    )

    # H4 (record 90): same-FN-frame pairs contrasting polysemy (10 pairs);
    # the 20 terms' dispersion spans the pool range; analysis correlational.
    fn_groups: dict[str, list[dict]] = {}
    for r in table:
        if r["fn_frame_count"] > 0:
            for f in FrameNetIndex.get().frames_of(r["term"]):
                fn_groups.setdefault(f, []).append(r)
    shared, used_h4 = [], set()
    for frame, rows in sorted(fn_groups.items()):
        rows = sorted(rows, key=lambda r: r["wn_senses"])
        if len(rows) < 2:
            continue
        lo, hi = rows[0], rows[-1]
        if {lo["term"], hi["term"]} & used_h4 or lo["term"] == hi["term"]:
            continue
        if hi["wn_senses"] - lo["wn_senses"] < 2:
            continue
        used_h4.update((lo["term"], hi["term"]))
        shared.append({
            "high": hi["term"], "low": lo["term"], "shared": f"FN:{frame}",
            "polysemy_gap": hi["wn_senses"] - lo["wn_senses"], "controls": ["wn_senses"],
        })
        if len(shared) >= 10:
            break
    pairs_h4 = shared

    # H5 (record 91): 24 stratified candidates (residual IC x prevalence,
    # inside the familiarity envelope); 8 clearest cells behavior-tested.
    env = _eligible(
        table,
        lambda r: (r.get("prevalence") or -9) >= PREVALENCE_ENVELOPE and r.get("ic_residual") is not None,
    )
    res = sorted(env, key=lambda r: r["ic_residual"])
    prev = sorted(env, key=lambda r: r["prevalence"])
    med_res = res[len(res) // 2]["ic_residual"] if res else 0.0
    med_prev = prev[len(prev) // 2]["prevalence"] if prev else 0.0
    cells = {
        "lo_res_lo_prev": [r for r in res if r["ic_residual"] < med_res and r["prevalence"] < med_prev],
        "lo_res_hi_prev": [r for r in res if r["ic_residual"] < med_res and r["prevalence"] >= med_prev],
        "hi_res_lo_prev": [r for r in res if r["ic_residual"] >= med_res and r["prevalence"] < med_prev],
        "hi_res_hi_prev": [r for r in res if r["ic_residual"] >= med_res and r["prevalence"] >= med_prev],
    }
    stratified = {cell: [r["term"] for r in rows[:6]] for cell, rows in cells.items()}
    clearest = [t for cell in ("lo_res_lo_prev", "lo_res_hi_prev", "hi_res_lo_prev", "hi_res_hi_prev")
                for t in stratified[cell][:2]]
    pairs_h5 = {"stratified_24": stratified, "behavior_tested": clearest,
                "median_split": {"ic_residual": med_res, "prevalence": med_prev}}

    # H8 (record 94): animate epistemic agent + inspectable
    # instrument/source/means vs bare cognition/perception. High group
    # requires the FN primary frame to have a core Agent/Cognizer/Inspector
    # FE AND an Instrument/Medium/Means core FE (or VN artifact roles), plus
    # an animate/organization VN Agent restriction.
    high8 = _eligible(
        table,
        lambda r: r["h8_structure"] and r["fn_agent_core"] >= 1
        and (r["fn_artifact_core"] >= 1 or r["vn_artifact_roles"] >= 1),
    )
    low8 = _eligible(
        table,
        lambda r: (not r["h8_structure"]) and r["wn_lexdomain"] in ("verb.cognition", "verb.perception"),
    )
    high_names = {r["term"] for r in high8}
    low8 = [r for r in low8 if r["term"] not in high_names]
    pairs_h8 = match_pairs(
        sorted(high8, key=lambda r: (-r["vn_artifact_roles"], r["term"]))[:30],
        low8,
        ["ic_mean", "frequency", "wn_senses"],
        10,
    )

    # H3 (record 89): scenario-graph-linked vs isolated frames.
    linked = _eligible(table, lambda r: r["fn_scenario_degree"] > 0 and r["fn_op_core"] is not None)
    isolated = _eligible(table, lambda r: r["fn_scenario_degree"] == 0 and r["fn_op_core"] is not None)
    linked_names = {r["term"] for r in linked}
    isolated = [r for r in isolated if r["term"] not in linked_names]
    pairs_h3 = match_pairs(
        sorted(linked, key=lambda r: -r["fn_scenario_degree"])[:30], isolated,
        ["fn_op_core", "vn_event_count", "ic_mean", "frequency"], 8,
    )

    # H6 (record 92): entailment/cause structure vs same-depth verbs without.
    rich6 = _eligible(table, lambda r: r["wn_entail_count"] + r["wn_cause_count"] >= 1)
    poor6 = _eligible(
        table,
        lambda r: r["wn_entail_count"] == 0 and r["wn_cause_count"] == 0,
    )
    rich_names = {r["term"] for r in rich6}
    poor6 = [r for r in poor6 if r["term"] not in rich_names]
    pairs_h6 = match_pairs(
        sorted(rich6, key=lambda r: (-(r["wn_entail_count"] + r["wn_cause_count"]), r["term"]))[:30],
        poor6,
        ["wn_depth", "wn_troponym_count", "fn_op_core", "ic_mean", "frequency"], 8,
    )
    _ = by_term  # reserved for audit tooling
    return {"H2": pairs_h2, "H3": pairs_h3, "H4": pairs_h4, "H5": pairs_h5,
            "H6": pairs_h6, "H8": pairs_h8}


def build_pool(table: list[dict]) -> dict:
    """Shared term pool (H7's 40-60 term pool) + per-hypothesis assignment.

    Priority order = decision record 95. Each hypothesis keeps at least
    POOL_MIN scenario-run terms; if the union exceeds POOL_CAP the weakest
    matched pairs (largest control distance) are dropped from the lowest
    priority first.
    """
    pairs = build_pairs(table)

    def pair_terms(hyp: str, n_keep: int) -> list[str]:
        plist = pairs[hyp]
        out: list[str] = []
        for p in plist:
            out.extend((p["high"], p["low"]))
            if len(out) >= 2 * n_keep:
                break
        return out

    wants = {
        "H2": pair_terms("H2", POOL_TARGET["H2"] // 2),
        "H8": pair_terms("H8", POOL_TARGET["H8"] // 2),
        "H5": list(pairs["H5"]["behavior_tested"]),
        "H3": pair_terms("H3", POOL_TARGET["H3"] // 2),
        "H6": pair_terms("H6", POOL_TARGET["H6"] // 2),
        "H4": [t for p in pairs["H4"][: POOL_TARGET["H4"] // 2] for t in (p["high"], p["low"])],
    }
    pool: list[str] = []
    in_pool: set[str] = set()
    kept: dict[str, list[str]] = {}
    for hyp in ("H2", "H8", "H5", "H3", "H6", "H4"):  # decision-95 order
        kept_h: list[str] = []
        for t in wants[hyp]:
            if t in in_pool:
                kept_h.append(t)
            elif len(pool) < POOL_CAP:
                pool.append(t)
                in_pool.add(t)
                kept_h.append(t)
        kept[hyp] = kept_h
    # ensure minimums: if a hypothesis fell below POOL_MIN, add its remaining
    # wanted terms (evicting nothing; POOL_CAP may be exceeded slightly)
    for hyp in ("H2", "H8", "H5", "H3", "H6", "H4"):
        while len(kept[hyp]) < POOL_MIN[hyp]:
            add = next((t for t in wants[hyp] if t not in in_pool), None)
            if add is None:
                break
            pool.append(add)
            in_pool.add(add)
            kept[hyp].append(add)
    pool.sort()

    by_term = {r["term"]: r for r in table}
    # s01 (scope/negative-control scenario) is run for H2, H8 and the H7
    # composite top-8; other terms run s03+s07 only (per-hypothesis "relevant
    # dev scenarios"; H7's 3-scenario evaluation uses the terms that have it).
    s01_terms = sorted(
        {t for h in ("H2", "H8") for t in kept[h]}
    )
    # H7 composite (pre-registered rank sum, record 93)
    rows = [by_term[t] for t in pool]
    env_res = [r["ic_residual"] for r in rows
               if r["ic_residual"] is not None and (r.get("prevalence") or -9) >= PREVALENCE_ENVELOPE]
    med_env_res = float(np.median(env_res)) if env_res else 0.0
    comp_z: dict[str, float] = {}
    for key in ("fn_op_core", "vn_event_count", "fn_scenario_degree", "prevalence"):
        for r, z in zip(rows, _zvals(_col(rows, key))):
            comp_z.setdefault(r["term"], 0.0)
            comp_z[r["term"]] += z
    for r, z in zip(rows, _zvals(_col(rows, "dispersion"))):
        comp_z[r["term"]] -= z
    for r in rows:
        comp_z[r["term"]] += (
            r["ic_residual"]
            if (r["ic_residual"] is not None and (r.get("prevalence") or -9) >= PREVALENCE_ENVELOPE)
            else med_env_res
        )
    composite = sorted(pool, key=lambda t: (-comp_z[t], t))
    concordant = [t for t in pool if by_term[t]["fn_frame_count"] > 0
                  and by_term[t]["vn_class_count"] > 0 and by_term[t]["wn_senses"] > 0]
    s01_terms = sorted(set(s01_terms) | set(composite[:8]))
    out = {
        "pool": pool,
        "kept": kept,
        "pairs": pairs,
        "s01_terms": s01_terms,
        "scenarios": ["s03", "s07"],
        "reps": 2,
        "conditions": ["compact", "expanded"],
        "control": {"scenario_instruction": "directive_under_test", "reps": 2},
        "h7": {
            "composite_ranking": composite,
            "composite_scores": {t: round(comp_z[t], 3) for t in pool},
            "concordant_terms": concordant,
            "components": ["fn_op_core+", "vn_event_count+", "fn_scenario_degree+",
                           "dispersion-", "ic_residual(in envelope)+", "prevalence+"],
        },
    }
    POOL_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def load_or_build(force: bool = False) -> tuple[list[dict], dict]:
    table = build_feature_table(force=force)
    if POOL_PATH.exists() and not force:
        pool = json.loads(POOL_PATH.read_text(encoding="utf-8"))
    else:
        pool = build_pool(table)
    return table, pool


if __name__ == "__main__":
    import sys

    force = "--force" in sys.argv
    table, pool = load_or_build(force=force)
    print(f"table: {len(table)} terms -> {TABLE_PATH}")
    print(f"pool: {len(pool['pool'])} terms -> {POOL_PATH}")
    for hyp in ("H2", "H8", "H5", "H3", "H6", "H4"):
        print(f"  {hyp}: {len(pool['kept'][hyp])} scenario-run terms, "
              f"{len(pool['pairs'][hyp]) if isinstance(pool['pairs'][hyp], list) else 'stratified'} pairs")
    print(f"  s01 terms: {len(pool['s01_terms'])}")
