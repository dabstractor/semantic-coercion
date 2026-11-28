# Staged linguistic corpora (PRD S6, task 10)

Local, CPU-only copies of the four NLTK corpora named in PRD section S6.
Downloaded with the NLTK downloader (NLTK 3.10.4) from the official
`nltk/nltk_data` GitHub repository:

```bash
python3 -m nltk.downloader framenet_v17 verbnet3 wordnet wordnet_ic
```

This directory **is** NLTK's `corpora/` directory: the packages sit directly
in `sc/corpora/<package>`, so the NLTK data root is the parent directory `sc/`
(see "Access" below).

## Contents, size, and license

Sizes are on-disk (unzipped) in this directory, as of staging.

| Package (dir) | What it is | Version | Size | License |
|---|---|---|---|---|
| `framenet_v17/` | FrameNet database, XML (frames, lexical units, fulltext annotations) | 1.7 | ~846 MB | Creative Commons Attribution 3.0 Unported (CC BY 3.0), per the nltk_data index and the FrameNet project |
| `verbnet3/` | VerbNet verb lexicon, one XML file per verb class | 3.3 | ~4.2 MB | Distributed with permission of the author (Karin Kipper-Schuler); see https://verbs.colorado.edu/verbnet/ |
| `wordnet/` | WordNet lexical database (synsets, `data.*`/`index.*`, exceptions) | 3.0 | ~35 MB | WordNet 3.0 license (Princeton University): free to use/copy/modify/distribute with the copyright notice and disclaimer reproduced on all copies — full text in `wordnet/LICENSE` |
| `wordnet_ic/` | WordNet information-content files (`ic-*.dat`) for WordNet::Similarity | 3.0 | ~33 MB | No separate license stated; distributed with WordNet 3.0. Values are derived from corpora that are **not** all freely redistributable (BNC, Treebank) — the derived `.dat` files are provided for use with WordNet 3.0 only (see `wordnet_ic/README`) |

Notes:

- The official `wordnet` package also bundles `psychnorms/` (~19 MB, psychNorms
  word-level norms, own `LICENSE.txt`); it is a passenger of the wordnet zip and
  is not required by the S6 snippets.
- Total: ~994 MB unzipped (the original `.zip` archives were removed after
  extraction).
- License metadata above is from the nltk_data package index
  (`index.xml`) and the license files bundled in each package; verify upstream
  terms before any redistribution or automated commercial use, as PRD S6
  instructs.

## Access patterns

NLTK resolves these packages as `corpora/<package>`, so point NLTK at the
**parent** of this directory:

```bash
# Option A: environment variable (data root = sc/, because sc/corpora/...)
export NLTK_DATA=/home/dustin/projects/semantic-coercion/sc

# Option B: in Python
import nltk
nltk.data.path.insert(0, "/home/dustin/projects/semantic-coercion/sc")
```

Then use the standard readers:

```python
from nltk.corpus import framenet as fn, wordnet as wn
from nltk.corpus import wordnet_ic
from nltk.corpus.reader.wordnet import information_content
from nltk.corpus.reader.verbnet import VerbnetCorpusReader

# VerbNet 3.3: NLTK 3.10 binds `nltk.corpus.verbnet` to the v2.1 "verbnet"
# package; the staged verbnet3 package is loaded directly:
vn = VerbnetCorpusReader(
    nltk.data.find("corpora/verbnet3"), r"(?!\.).*\.xml", version="3.3"
)
```

Caveats discovered while staging (NLTK 3.10.4):

- `from nltk.corpus import verbnet3` (as written in the PRD snippet) does not
  exist in NLTK 3.9/3.10 — use the direct `VerbnetCorpusReader(..., version="3.3")`
  form above. All other snippet calls (`classids`, `lemmas`, `frames`) are
  unchanged.
- NLTK 3.10 refuses to load corpus data from group/world-writable paths
  ("Security Violation" / RuntimeWarning). The extracted dirs were chmod'ed
  `go-w`; keep `sc/corpora` private to the owner (`chmod -R go-w sc/corpora`)
  if files are re-extracted.

## Verifying the PRD S6 snippets

`verify_s6.py` in this directory runs the PRD S6 illustrative snippet
(framenet `frames_by_lemma`, verbnet `classids`/`lemmas`/`frames`, wordnet +
wordnet_ic `information_content`) against these local corpora, with only the
verbnet import adaptation noted above:

```bash
cd /home/dustin/projects/semantic-coercion
python3 sc/corpora/verify_s6.py
```

Verified output (exit code 0), abbreviated:

```text
Scrutiny This frame concerns a Cognizer ... ['analyse.v', ..., 'scrutinize.v', ...]
assessment-34.1 ['analyse', 'analyze', ..., 'inspect', ...] [{...frames...}]
investigate-35.4 ['canvass', 'explore', ..., 'inspect', ...] [{...frames...}]
examine carefully for accuracy with the intent of verification [] 11.308240500879958
attend academic courses without getting credit [] 12.629996340862277
```

## Reproducing the download

```bash
pip install nltk          # 3.10.4 used here
python3 -m nltk.downloader -d <tmpdir> framenet_v17 verbnet3 wordnet wordnet_ic
# then move <tmpdir>/corpora/* into sc/corpora/ and remove the .zip files
```

Sources (all under `nltk/nltk_data` gh-pages): `packages/corpora/framenet_v17.zip`,
`verbnet3.zip`, `wordnet.zip`, `wordnet_ic.zip`.

---

# Task 11: psychNorms + O*NET 31.0 (word norms + occupational task language)

Staged 2026-11-25, local CPU only, no NIM/hosted inference. Two free databases
named in PRD S6 that are **not** NLTK packages: the psychNorms word-norm metabase
(GitHub) and the O*NET occupational database (onetcenter.org).

## Contents, size, and license

| Path | What it is | Version / commit | Size | License |
|---|---|---|---|---|
| `psychnorms/` | git clone of `zak-hussain/psychnorms` (metabase of 291 psychological word norms) | `4c61a609` (HEAD, depth-1 clone) | ~19 MB | **CC BY-NC-SA 4.0** (`psychnorms/LICENSE.txt`); cite Hussain, Mata, Newell & Wulff (2024), arXiv:2412.04936 |
| `psychnorms/psychNorms_metadata.csv` | metadata for all 291 norms: `norm, description, citation, category, source` | — | 106 KB | same as above |
| `psychnorms/psychNorms.zip` | word-level metabase; contains `psychNorms.csv` = **107,085 words × 291 norm columns** (52.7 MB uncompressed). Kept zipped; parse on demand | — | 9.7 MB | same as above |
| `onet/db_31_0_csv/*.csv` | O*NET 31.0 Database, individual CSV files | **31.0** (current as of 2026-11-25, verified on the database page) | ~58 MB | **CC BY 4.0** (see below) |
| `psychnorms_discovery_signals.csv` | derived summary: top psychNorms norms per PRD S2 discovery signal, with word-level coverage counts (32 rows) | generated locally 2026-11-25 | 7 KB | derived from psychNorms → CC BY-NC-SA 4.0 |

### psychNorms metadata, parsed

291 norms in 27 categories. Source mix: `lit_search` 128, `experiential_attributes`
65, `SCOPE` 52, `SCOPE & lit_search` 46. Category counts (top): sensory 36,
emotion 31, space/time/quantity 25, familiarity 22, valence 18, age_of_acquisition
16, motor 16, social/moral 16, imageability 14, animacy 14, semantic_diversity 11,
frequency 10, semantic_decision 10, arousal 9.

Top norms for the PRD S2 discovery signals (coverage = words with a non-empty
value in `psychNorms.csv`; full top-4-per-signal list in
`psychnorms_discovery_signals.csv`):

| PRD S2 signal | Best psychNorms norm(s) | Coverage | Why |
|---|---|---|---|
| Frequency | `frequency_lund` (79,671), `frequency_subtlexus` (57,214) | 57–80k words | log10 corpus frequency; low-frequency words risk poor model recall |
| Familiarity / model recognition | `prevalence_brysbaert` (61,853), `familiarity_brysbaert` (37,056), `aoa_kuperman` (30,873) | 31–62k words | % people who know the word; AoA as proxy for how early a word enters training data |
| Ambiguity | `context_diversity_subtlexuk` (61,843), `context_diversity_subtlexus` (57,214) | 57–62k words | contextual diversity ≈ polysemy; high values = less stable interpretation (only 553 words for `polysemy_armstrong`, so context diversity is the usable signal) |
| Conceptual specificity | `concreteness_brysbaert` (37,056) | 37k words | abstract words (low concreteness) may carry more procedural/steering meaning |
| Associated attributes | `n_features_buchanan` (4,381) | 4.4k words | number of listed features ≈ richness of associated knowledge |
| Emotional load | `valence_mohammad`, `arousal_mohammad`, `dominance_mohammad` (19,382 each) | 19k words | affective norms as a secondary steering-power hypothesis |

### O*NET 31.0 files staged (`onet/db_31_0_csv/`)

Downloaded as individual files from the "Individual files" tab of
https://www.onetcenter.org/database.html (`/dl_files/database/db_31_0_csv/`):

| File | Rows | Contents |
|---|---|---|
| `task_statements.csv` | 18,838 | occupational task statements across 923 O*NET-SOC codes (14,071 Core) — the raw procedural language |
| `task_ratings.csv` | 165,780 | task ratings: IM importance 18,420, RT relevance 18,420, FT frequency 128,940 (scale anchors in `task_categories.csv`) |
| `work_activities.csv` | 74,702 | per-occupation ratings of the 41 generalized work activities (GWAs) |
| `tasks_to_dwas.csv` | 24,087 | task → detailed work activity (DWA) mappings, 2,085 distinct DWAs |
| `gwas_to_iwas_to_dwas.csv` | 2,087 | GWA → IWA → DWA hierarchy: 41 GWAs, 332 IWAs, 2,087 DWAs (the "2,000+ work activities") |
| `occupation_data.csv` | 1,016 | occupation titles + descriptions |
| `task_categories.csv` | 7 | frequency-scale category anchors |

**O*NET license (verified 2026-11-25 on https://www.onetcenter.org/license_db.html
and the database page):** the downloadable files of the O*NET 31.0 Database are
licensed under **Creative Commons Attribution 4.0 International (CC BY 4.0)**;
credit the O*NET 31.0 Database and the U.S. Department of Labor, Employment and
Training Administration, link to the license, and indicate changes. Required
attribution when used verbatim:

> This page includes information from the O*NET 31.0 Database by the U.S.
> Department of Labor, Employment and Training Administration (USDOL/ETA). Used
> under the CC BY 4.0 license. O*NET® is a trademark of USDOL/ETA.

## How this feeds candidate discovery (PRD S2)

Both corpora are **discovery-signal sources, not effectiveness measurements** —
per PRD S2 the signals (familiarity, ambiguity, frequency, specificity, implied
procedures) are candidate-ranking hypotheses that must be validated through the
`sc/runner.py` calibration runs before any signal is trusted.

- **psychNorms → rank word-level candidates.** Join the lowercase words/phrases in
  `sc/candidates.json`, `semantic_lexicon.tsv`, `starter_vocab.tsv` against
  `psychNorms.csv` (keyed on the `word` column, parsed from `psychNorms.zip`) and
  score candidates by the norms in the table above — e.g. prefer high
  `prevalence_brysbaert` (reliably recognized), log the `context_diversity_*`
  ambiguity, and flag low-`concreteness` items as procedurally dense. Multi-word
  phrases: average the per-word values and mark the join as approximate.
- **O*NET → mine established procedural phrases.** Extract verb phrases from the
  18,838 `task_statements.csv` rows and from DWA names in
  `gwas_to_iwas_to_dwas.csv` (e.g. "Review art or design materials."); filter to
  high-importance tasks via `task_ratings.csv` IM/RT ≥ 4 and to relevant
  professions via `occupation_data.csv` (management 11-xxxx, legal, scientific,
  technical). Each mined phrase becomes a `candidates.json` entry with
  provenance `O*NET 31.0 task_statements/DWA <code>`.
- **Planned normalization** (per PURPOSE.md): load both into SQLite — psychNorms
  keyed by `word`, O*NET keyed by `O*NET-SOC Code` + `Task ID` — alongside the
  existing candidates store. The raw files here stay untouched as provenance.

## Reproducing the downloads

```bash
# psychNorms (commit 4c61a609609d405b31b92b415a4f6e601412d422)
git clone --depth 1 https://github.com/zak-hussain/psychnorms.git sc/corpora/psychnorms

# O*NET 31.0 individual CSV files (check https://www.onetcenter.org/database.html
# for the current db_NN_N version first)
cd sc/corpora/onet/db_31_0_csv
for f in task_statements.csv task_ratings.csv work_activities.csv \
         tasks_to_dwas.csv gwas_to_iwas_to_dwas.csv occupation_data.csv \
         task_categories.csv; do
  curl -O "https://www.onetcenter.org/dl_files/database/db_31_0_csv/$f"
done
```

Caveats: psychNorms is **NC-SA** — non-commercial use only, share-alike, and the
paper must be cited; the SCOPE-derived norms cover a reduced (higher-frequency)
word set, so objective norms (frequency, POS) skew to common words. O*NET is
CC BY 4.0 — keep the attribution line above wherever the data is used verbatim.
