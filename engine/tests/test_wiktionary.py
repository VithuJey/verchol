"""Wiktionary as the third source (D-20) and labels by meaning (D-21). Records are made up."""

import pytest

from verchol.dedr import DedrLexicon
from verchol.mtl import MtlLexicon
from verchol.origin import Label, OriginEngine
from verchol.sorkuvai import Entry, EtymologicalDictionary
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


def contested(tmp_path, school, *records, etymology="", reviews=(), wiktionary=()):
    """படம் "cloth", a loan in the Lexicon, with what the school says about each word."""
    d = EtymologicalDictionary(tmp_path / f"{len(list(tmp_path.iterdir()))}.jsonl")
    for word, entries in school.items():
        d.keep(word, [Entry(word, *e) for e in entries])
    lexicon = MtlLexicon([rec("படம்¹", "Cloth", "Sanskrit", "paṭa", more="Picture"), rec("படை", "To paint"), *records])
    e = OriginEngine(lexicon, DedrLexicon([tamil("paṭai", "to paint")]), None, reviews,
                     Wiktionary([wiki("படம்", "picture", etymology=etymology), *wiktionary]), d)
    return e, e.decide("படம்")


def test_a_loan_is_contested_if_pavanars_school_has_it_from_tamil(tmp_path):
    """D-29. All sources are shown, each on its side."""
    school = {"படம்": [("cloth for wear", "பட்டம் → படம்"), ("instep", "Skt. x → த. படம்")]}
    e, r = contested(tmp_path, school, etymology="From படை.", wiktionary=[
        wiki("படம்", "cloth", SANSKRIT), wiki("படம்", "cloth or picture", etymology="Unknown.")])
    s = r.senses[0]
    assert (r.label, s.decision.label, s.decision.language) == (Label.CONTESTED, Label.CONTESTED, "Sanskrit")
    assert [x.source for x in s.decision.evidence] == ["Madras Tamil Lexicon", "Wiktionary"]
    assert [(x.source, x.says) for x in s.also] == [
        ("Pavanar's school", "cloth for wear: பட்டம் → படம்"), ("Wiktionary", "picture: From படை.")]
    assert [x.says for x in s.other] == ["cloth or picture: Unknown."]
    assert e.decide_entry(s.id).label == Label.FOREIGN  # what compounds rest on
    assert contested(tmp_path, school)[1].label == Label.CONTESTED  # the school is enough
    assert contested(tmp_path, school, rec("படம்²", "Hood", "Sanskrit", "x"))[1].label == Label.CONTESTED  # the main meaning
    assert contested(tmp_path, school, reviews=[
        {"id": s.id, "label": "foreign", "reason": "r", "reviewer": "v", "date": "d"}])[1].label == Label.FOREIGN


def test_what_does_not_make_a_loan_contested(tmp_path):
    def label(origin, *records, meaning="cloth", **school):
        return contested(tmp_path, {"படம்": [(meaning, origin)], **school}, *records)[1].label

    assert label("") == label("Skt. paṭa → த. படம்") == Label.FOREIGN
    assert label("பட்டம் → படம்", meaning="instep") == Label.FOREIGN
    assert label("பட்டம் → படம்", meaning="picture of a mother, milk") == Label.FOREIGN  # shares one word of a later meaning
    assert label("படை + அம்") == Label.FOREIGN  # only names the parts
    loan = rec("கடம்", "Pot", "Sanskrit", "x")
    assert label("கடம் → படம்", loan) == Label.FOREIGN
    assert label("கடம் → படம்", loan, கடம்=[("pot", "கள் → கடம்")]) == Label.CONTESTED


def test_contested_through_a_reference_and_beside_a_dravidian_meaning(tmp_path):
    see = {"headword": "படமு", "translit": "paṭamu", "see": "படம்¹", "url": "https://x/?page=900"}
    e, _ = contested(tmp_path, {"படம்": [("cloth", "பட்டம் → படம்")]}, see)
    assert e.decide("படமு").label == Label.CONTESTED
    d = EtymologicalDictionary(tmp_path / "gem.jsonl")
    d.keep("மணி", [Entry("மணி", "gem", "முள் → மணி")])
    gem = OriginEngine(MtlLexicon([rec("மணி", "Gem", "Sanskrit", "maṇi", more="Bell")]), DedrLexicon([tamil("maṇi", "bell")]),
                       None, (), Wiktionary([]), d).decide("மணி")
    assert gem.label == Label.CONTESTED and [s.decision.label for s in gem.senses] == [Label.CONTESTED, Label.TAMIL]


def test_a_later_meaning_and_a_reference_count_too(tmp_path):
    """D-32. ஆயுதம் only says "see ஆய்தம்2", where "weapon, arms" is the second meaning."""
    school = {"படம்": [("", "", "", "பட்டம்2")], "பட்டம்": [("kite", "x → பட்டம்"), ("leaf", "பட்டு → பட்டம்", "cloth for wear / sail")]}
    e = contested(tmp_path, {"பட்டம்": [], **school})[0]
    assert e.decide("படம்").label == Label.FOREIGN  # no பட்டம்2 there
    d = EtymologicalDictionary(tmp_path / "see.jsonl")
    d.keep("படம்", [Entry("படம்1", "", "", see="பட்டம்2")])
    d.keep("பட்டம்", [Entry("பட்டம்2", "leaf", "பட்டு → பட்டம்", "cloth for wear / sail")])
    r = OriginEngine(MtlLexicon([rec("படம்", "Cloth", "Sanskrit", "paṭa")]), DedrLexicon([]), None, (), Wiktionary([]),
                     EtymologicalDictionary(tmp_path / "see.jsonl")).decide("படம்")
    assert r.label == Label.CONTESTED
    assert [(x.entry, x.says) for x in r.senses[0].also] == [("பட்டம்2", "cloth for wear: பட்டு → பட்டம்")]


def test_an_answer_that_comes_later(tmp_path):
    e, r = contested(tmp_path, {})
    assert r.label == Label.FOREIGN
    e.learn("படம்", [Entry("படம்", "cloth", "பட்டம் → படம்")])
    assert e.decide("படம்").label == Label.CONTESTED


def test_dedr_says_the_same():
    """D-30. In 5072 every Tamil form has only "id."; the meaning stands with the Telugu ones."""
    fenugreek = tamil("ventayam", "id")
    fenugreek["forms"].append({"language": "Telugu", "form": "menti", "gloss": "fenugreek"})
    d = engine([rec("வெந்தயம்", "Fenugreek", "Sanskrit", "menthikā")], [], [fenugreek]).decide("வெந்தயம்").senses[0].decision
    assert d.label == Label.TAMIL and "id. (as Telugu menti: fenugreek)" in d.evidence[0].says
