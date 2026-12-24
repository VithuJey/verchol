"""Wiktionary as the third source (D-20) and labels by meaning (D-21). Records are made up."""

import pytest

from verchol.dedr import DedrLexicon
from verchol.mtl import MtlLexicon
from verchol.origin import Label, OriginEngine
from verchol.wiktionary import Wiktionary, origin

from test_origin import rec, tamil


def wiki(word, gloss, *origins, pos="noun", **more):
    return {"word": word, "pos": pos, "gloss": gloss, "url": "w", **more,
            "origin": [{"how": how, "language": language, "form": "x"} for how, language in origins]}


def engine(records, wiktionary, dedr=()):
    return OriginEngine(MtlLexicon(records), DedrLexicon(list(dedr)), None, (), Wiktionary(wiktionary))


SANSKRIT = ("borrowed", "Sanskrit")
ROOT = ("inherited", "Proto-Dravidian")


@pytest.mark.parametrize("record, expected", [
    (wiki("அ", "a", ("borrowed", "Urdu"), ("derived", "Persian")), ("foreign", "Urdu")),
    (wiki("அ", "a", ("inherited", "Old Tamil"), SANSKRIT), ("foreign", "Sanskrit")),
    (wiki("அ", "a", ("inherited", "Old Tamil"), ROOT), ("tamil", "")),
    (wiki("அ", "a", ("borrowed", "Telugu")), ("other_dravidian", "Telugu")),
    (wiki("அ", "a", ("inherited", "Old Tamil")), None),
    (wiki("அ", "a", SANSKRIT, ROOT), None),
    (wiki("அ", "a", SANSKRIT, doubtful=True), None),
    (wiki("அ", "a", SANSKRIT, built=True), None),
    (wiki("அ", "a"), None),
])
def test_what_an_origin_settles(record, expected):
    assert origin(record) == expected


def test_it_comes_after_dedr_and_the_lexicon():
    loan = [wiki("அகம்", "house", SANSKRIT)]
    assert engine([rec("அகம்", "House")], loan).decide("அகம்").label == Label.FOREIGN
    assert engine([rec("அகம்", "House", "Telugu", "x")], loan).decide("அகம்").label == Label.DRAVIDIAN
    assert engine([rec("அகம்", "House")], loan, [tamil("akam", "house")]).decide("அகம்").label == Label.TAMIL


def test_only_the_same_first_meaning_counts():
    pot = wiki("சட்டி", "earthen vessel, pot", ROOT, more="lotus")
    e = engine([rec("சட்டி¹", "Pot"), rec("சட்டி²", "Lotus")], [pot])
    assert [s.decision.label for s in e.decide("சட்டி").senses] == [Label.TAMIL, Label.UNCLEAR]


def test_it_does_not_call_a_starred_or_grantha_word_tamil():
    starred = rec("அகம்", "House", page=5, non_tamil=True)
    assert engine([starred], [wiki("அகம்", "house", ROOT)]).decide("அகம்").label == Label.FOREIGN_OR_HYBRID
    assert engine([rec("ஜகம்", "House")], [wiki("ஜகம்", "house", ROOT)]).decide("ஜகம்").label == Label.FOREIGN


def test_word_only_wiktionary_lists():
    e = engine([], [wiki("இந்தோனேசியா", "Indonesia", ("borrowed", "English"))])
    r = e.decide("இந்தோனேசியாவில்")
    assert (r.label, r.senses[0].headword, r.senses[0].decision.language, r.note) == (
        Label.FOREIGN, "இந்தோனேசியா", "English", "ending removed")


TAMIL, LOAN, OPEN = {"cognates": [{"language": "Kannada", "form": "x"}]}, {"language": "Sanskrit", "form": "x"}, {}


@pytest.mark.parametrize("kinds, label, note", [
    ((TAMIL, LOAN), Label.BY_MEANING, ""),
    ((OPEN, TAMIL, LOAN), Label.BY_MEANING, ""),
    ((TAMIL, OPEN), Label.TAMIL, "1 other meaning is unclear"),
    ((LOAN, OPEN, OPEN), Label.FOREIGN, "2 other meanings are unclear"),
    ((OPEN, TAMIL), Label.UNCLEAR, "the main meaning is unclear"),
    ((OPEN, OPEN), Label.UNCLEAR, ""),
])
def test_one_label_for_several_meanings(kinds, label, note):
    r = engine([rec(f"அகம்{n}", g, **k) for n, g, k in zip("¹²³", ("Sheep", "House", "Sin"), kinds)], []).decide("அகம்")
    assert (r.label, r.note) == (label, note)


def test_wiktionary_says_which_meaning_is_the_main_one():
    records = [rec("அகம்¹", "Sheep"), rec("அகம்²", "House", **TAMIL)]
    r = engine(records, [wiki("அகம்", "house, home")]).decide("அகம்")
    assert (r.label, r.note) == (Label.TAMIL, "1 other meaning is unclear")


def test_a_loan_shows_what_wiktionary_says_without_following_it():
    """D-28. படம் "cloth" from Sanskrit; Wiktionary has only its later meaning, from a Tamil word."""
    picture = wiki("படம்", "drawing, picture", etymology="From படை.")
    instep = wiki("படம்", "instep", etymology="From x.")
    s = engine([rec("படம்", "Cloth", "Sanskrit", "paṭa", more="Picture, map")], [picture, instep]).decide("படம்").senses[0]
    assert s.decision.label == Label.FOREIGN and all(x.source != "Wiktionary" for x in s.decision.evidence)
    assert [x.says for x in s.also] == ["drawing, picture: From படை."]
    assert engine([rec("படம்", "Picture", "Tamil", "படை")], [picture]).decide("படம்").senses[0].also == ()
