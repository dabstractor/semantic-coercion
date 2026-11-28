"""Verify the PRD S6 illustrative exploration snippets against the staged corpora.

Run from anywhere:

    python3 sc/corpora/verify_s6.py

The corpora live in this directory (sc/corpora/<package>), so the parent
directory (sc/) is registered as an NLTK data root, making the packages
resolvable as "corpora/<package>" without touching the system nltk_data.

Note: the PRD snippet uses `from nltk.corpus import verbnet3 as vn`. NLTK 3.10
exposes the VerbNet reader as `nltk.corpus.verbnet` bound to the "verbnet"
(v2.1) package, so the staged "verbnet3" (v3.3) package is loaded here via
VerbnetCorpusReader(version="3.3"); the calls below are otherwise verbatim.
"""

import os

import nltk

# sc/corpora is NLTK's "corpora" dir; its parent is the data root.
SC_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if SC_ROOT not in nltk.data.path:
    nltk.data.path.insert(0, SC_ROOT)

from nltk.corpus import framenet as fn  # noqa: E402
from nltk.corpus import wordnet as wn  # noqa: E402
from nltk.corpus import wordnet_ic  # noqa: E402
from nltk.corpus.reader.verbnet import VerbnetCorpusReader  # noqa: E402
from nltk.corpus.reader.wordnet import information_content  # noqa: E402

vn = VerbnetCorpusReader(
    nltk.data.find("corpora/verbnet3"), r"(?!\.).*\.xml", version="3.3"
)

for frame in fn.frames_by_lemma(r"scrutinize\.v"):
    print(frame.name, frame.definition, list(frame.lexUnit.keys()))

for cls in vn.classids(lemma="inspect"):
    print(cls, vn.lemmas(cls), vn.frames(cls))

ic = wordnet_ic.ic("ic-brown.dat")
for sense in wn.synsets("audit", pos=wn.VERB):
    print(sense.definition(), sense.entailments(), information_content(sense, ic))
