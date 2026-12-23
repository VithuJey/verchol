"""Root + suffix candidates (draft). Lexicon records are made up, except where noted."""

import shutil

import pytest
from conftest import SEED

from verchol.candidates import CandidateGenerator
from verchol.morph import ThamizhiMorph
from verchol.mtl import MtlLexicon


def derived(word, root):
    return {"headword": word, "certainty": "certain", "origin": [{"language": "Tamil", "form": root}]}


GEN = CandidateGenerator(MtlLexicon([
    *({"headword": h} for h in ("அகடு", "இகடு", "உகடு", "எகடு", "மகன்")),
    derived("அகடல்", "அகடு"), derived("இகடல்", "இகடு"), derived("உகடல்", "உகடு"),
    {"headword": "பகரம்", "certainty": "certain", "origin": [{"language": "Sanskrit", "form": "xa"}]},
]))


def test_pattern_is_learned_from_lexicon_pairs_and_cites_them():
    (c,) = GEN.generate("எகடல்")
    assert (c.kind, c.root, c.suffix) == ("pattern", "எகடு", "-u > -al")
    assert c.sources[0].startswith("3 Lexicon pairs") and c.sources[1] == "MTL எகடு"


def test_a_root_no_dictionary_lists_is_never_proposed():
    assert GEN.generate("ஒகடல்") == []


def test_printed_foreign_origin_comes_first_and_is_named():
    assert GEN.generate("பகரம்")[0].root == "Sanskrit xa"


def test_compound_of_two_listed_words():
    assert [(c.root, c.suffix) for c in GEN.generate("அகடுமகன்") if c.kind == "compound"] == [("அகடு", "+ makaṉ")]


@pytest.mark.skipif(not shutil.which("flookup"), reason="foma is not installed")
def test_real_models_strip_inflections():
    morph = ThamizhiMorph(SEED.parents[1] / "thamizhi-morph")
    assert "காலம்" in {a.lemma for a in morph.analyse("காலத்தில்")}
    assert morph.analyse("ஃஃஃ") == []
