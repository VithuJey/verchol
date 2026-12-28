"""Tamil, foreign or hybrid (D-17). Records are made up, except in the last test."""

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from verchol import api
from verchol.dedr import DedrLexicon
from verchol.morph import ThamizhiMorph
from verchol.mtl import MtlLexicon
from verchol.origin import Label, OriginEngine
from verchol.reviews import ReviewLog
from verchol.sorkuvai import EtymologicalDictionary
from verchol.translit import translit

DATA = Path(__file__).resolve().parents[2] / "data"


def rec(head, gloss, language=None, form="", page=900, certainty="certain", **more):
    out = {"headword": head, "translit": translit(head.split("-")[0].rstrip("¹²³")), "gloss": gloss,
           "url": f"https://x/?page={page}", **more}
    if language:
        out |= {"certainty": certainty, "origin": [{"language": language, "form": form}]}
    return out


def tamil(form, gloss, entry="1", **more):
    return {"entry": entry, "url": "u", "forms": [{"language": "Tamil", "form": form, "gloss": gloss}], **more}


def engine(records, dedr=(), reviews=()):
    return OriginEngine(MtlLexicon(records), DedrLexicon(list(dedr)), None, reviews)


COMPOUND = rec("எலிமருந்து", "Ratsbane", "Tamil", "எலி", translit="eli-maruntu", compound=True, last_part_omitted=True)


def test_dedr_decides_before_the_lexicon():
    r = engine([rec("மீன்", "Fish", "Sanskrit", "mīna")], [tamil("mīṉ", "fish", "4885")]).decide("மீன்")
    assert r.label == Label.TAMIL
    assert [(e.source, e.entry) for e in r.senses[0].decision.evidence] == [("DEDR", "4885")]


def test_dedr_points_to_another_form_for_the_meaning():
    """"uruvam = uru n." (D-36)"""
    entry = tamil("uru", "to appear; n. shape, idol")
    entry["forms"].append({"language": "Tamil", "branch": "South", "form": "uruvam", "gloss": "= uru n"})
    e = engine([rec("உருவம்", "Shape, figure", "Sanskrit", "rūpa")], [entry])
    d = e.decide("உருவம்").senses[0].decision
    assert d.label == Label.TAMIL
    assert d.evidence[0].says == "uruvam: = uru n. (to appear; n. shape, idol)"


def test_same_spelling_with_another_meaning_goes_to_the_lexicon_and_is_flagged():
    r = engine([rec("பூசை¹", "Cat"), rec("பூசை²", "Worship", "Sanskrit", "pūjā")], [tamil("pūcai", "cat")]).decide("பூசை")
    assert [s.decision.label for s in r.senses] == [Label.TAMIL, Label.FOREIGN]
    assert (r.label, r.senses[1].decision.language) == (Label.BY_MEANING, "Sanskrit")
    assert "another meaning" in r.senses[1].decision.check


def test_later_meaning_does_not_overrule_a_loan():
    e = engine([rec("மணி", "Gem", "Sanskrit", "maṇi", more="Bell"), rec("மணியம்", "X", "Tamil", "மணி")], [tamil("maṇi", "bell")])
    r = e.decide("மணி")
    assert r.label == Label.BY_MEANING
    assert [(s.gloss, s.decision.label) for s in r.senses] == [("Gem", Label.FOREIGN), ("bell", Label.TAMIL)]
    assert e.decide("மணியம்").label == Label.UNCLEAR  # which meaning it is built on is for the owner
    before = r.senses
    e.review({"id": "mtl:900:மணி", "label": "foreign", "reason": "the gem", "reviewer": "V", "date": "2026-12-28"})
    assert (e.decide("மணியம்").label, e.decide("மணியம்").senses[0].decision.language) == (Label.FOREIGN, "Sanskrit")
    assert e.decide("மணி").senses == before  # the word itself still has both (D-36)


def test_dedr_appendix_is_foreign():
    e = engine([rec("அகடு", "Trick")], [tamil("akaṭu", "trick", "App. 1", appendix=True)])
    assert e.decide("அகடு").label == Label.FOREIGN


def test_origin_is_followed_to_the_last_root():
    e = engine([rec("காலம்", "Time", "Sanskrit", "kāla"), rec("காலை", "Morning", "Tamil", "காலம்")])
    d = e.decide("காலை").senses[0].decision
    assert (d.label, d.language, len(d.evidence)) == (Label.FOREIGN, "Sanskrit", 2)


@pytest.mark.parametrize("second, label", [
    (rec("மருந்து", "Poison", "Sanskrit", "x"), Label.HYBRID),
    (rec("மருந்து", "Poison", "Telugu", "x"), Label.DRAVIDIAN),
    (rec("மருந்து", "Poison", cognates=[{"language": "Kannada", "form": "x"}]), Label.TAMIL),
    (rec("மருந்து", "Poison", "Sanskrit", "x", certainty="compare"), Label.UNCLEAR),
    (rec("வேறு", "Other"), Label.UNCLEAR),
])
def test_compound_parts_are_combined(second, label):
    d = engine([COMPOUND, second], [tamil("eli", "rat")]).decide("எலிமருந்து").senses[0].decision
    assert [p.form for p in d.parts] == ["எலி", "மருந்து" if second["headword"] == "மருந்து" else "maruntu"]
    assert d.label == label


def test_an_urdu_word_in_the_brackets_is_no_dravidian_cognate():
    assert engine([rec("அகம்", "X", cognates=[{"language": "Urdu", "form": "x"}])]).decide("அகம்").label == Label.UNCLEAR


def test_no_tamil_word_begins_with_these_letters():
    e = engine([rec("ரூசு", "X"), rec("ரெண்டு", "Two", see="இரண்டு"), rec("இரண்டு", "Two"), rec("இறக்கை", "Wing"),
                rec("ரக்கை", "Wing"), rec("டமாரெனல்", "Onom. expr."), rec("லே", "Hallo"), rec("யாரி", "X"), rec("ரூசுமரம்", "", see="ரூசு")],
               [tamil("iraṇṭu", "two"), tamil("iṟakkai", "wing", "2")])
    assert [e.decide(w).label.value for w in ("ரூசு", "ரூசுமரம்", "ரோட்டரி", "ரெண்டு")] == ["foreign"] * 3 + ["tamil"]
    assert "ரூ" in e.decide("ரூசு").senses[0].decision.evidence[0].says
    # short for a Tamil word, a sound, a call, an allowed beginning, an ending written apart
    for w in ("ரக்கை", "டமாரெனல்", "லே", "யாரி", "டமாலென்று", "யும்", "யின்"):
        assert e.decide(w).label == Label.UNCLEAR, w


def test_a_sanskrit_prefix_is_only_a_hint():
    e = engine([rec("உபகாரம்", "Help", "Sanskrit"), rec("உப்பு", "Salt"), rec("உபவனி", "X"), rec("உபரசம்", "Y", "Sanskrit")])
    assert e.decide("உபவனி").label == Label.UNCLEAR
    assert e.question(e.decide("உபவனி").senses[0].id).hint.endswith("உப: 2 foreign or hybrid, 0 Tamil or Dravidian")
    assert e.question(e.decide("உப்பு").senses[0].id).hint == ""


def test_doubtful_origin_settles_nothing():
    assert engine([rec("அகம்", "House", "Sanskrit", "x", certainty="doubtful")]).decide("அகம்").label == Label.UNCLEAR


def test_unnumbered_reference_to_disagreeing_homonyms_is_asked():
    e = engine([rec("அக¹", "House", cognates=[{"language": "Kannada", "form": "x"}]), rec("அக²", "Sin", "Sanskrit", "x"),
                rec("அகவை", "Age", "Tamil", "அக")])
    assert e.decide("அகவை").senses[0].decision.waits_for == {"which:அக"}


def test_dedr_also_decides_the_first_part_of_a_compound():
    """D-33: உரு "form" is Tamil by DEDR, so உருவாகு is Tamil too, though the Lexicon prints "rūpa + …"."""
    def built(head, roman, gloss):
        return rec(head, gloss, "Sanskrit", "rūpa", translit=roman, compound=True, last_part_omitted=True)
    records = [rec("உரு³", "Form, shape", "Sanskrit", "rūpa"), rec("ஆ⁶-தல்", "To arise"), rec("ஆ⁸", "Cow", "Sanskrit", "x"),
               rec("சாலை", "Hall", "Sanskrit", "šālā"),
               built("உருவா-தல்", "uru-v-ā-", "To assume a form"), built("உருச்சாலை", "uru-c-cālai", "Gallery")]
    become = tamil("ā", "to arise", "333")
    e = engine(records, [tamil("uru", "shape, form", "657"), become])
    d = e.decide("உருவாகிறது").senses[0].decision
    assert (d.label, [(p.form, p.label, p.gloss) for p in d.parts]) == (
        Label.TAMIL, [("உரு", Label.TAMIL, "Form"), ("ஆ", Label.TAMIL, "To arise")])
    assert "from Sanskrit rūpa. DEDR, which comes first" in d.evidence[0].says and d.evidence[1].entry == "657"
    assert e.decide("உருச்சாலை").label == Label.FOREIGN  # two loans: it may have been borrowed whole
    d = engine(records, [become]).decide("உருவாகிறது").senses[0].decision  # DEDR lacks உரு: the Lexicon decides
    assert (d.label, d.parts[0].form, d.parts[0].label) == (Label.HYBRID, "உரு", Label.FOREIGN)


@pytest.mark.parametrize("record, label", [
    (rec("அகம்", "House", page=506), Label.TAMIL),
    (rec("அகம்", "House", page=507), Label.UNCLEAR),
    (rec("அகம்", "House", page=506, supplement=True), Label.UNCLEAR),
    (rec("அகம்", "House", "Sanskrit", "x", page=5, certainty="compare"), Label.UNCLEAR),
    (rec("அகம்", "House", page=5, non_tamil=True), Label.FOREIGN_OR_HYBRID),
    (rec("ஜகம்", "House"), Label.FOREIGN),
])
def test_asterisk_and_grantha(record, label):
    word = record["headword"]
    assert engine([record]).decide(word).label == label


def test_unprinted_part_may_be_a_verb():
    records = [COMPOUND, rec("மருந்து¹-தல்", "To shrink", cognates=[{"language": "Kannada", "form": "x"}]),
               rec("மருந்து²", "Tunnel", "Sanskrit", "x")]
    d = engine(records, [tamil("eli", "rat")]).decide("எலிமருந்து").senses[0].decision
    assert (d.label, d.waits_for) == (Label.UNCLEAR, {"part:maruntu"})


def test_grantha_word_the_sources_call_tamil_is_asked_once():
    cognates = [{"language": "Kannada", "form": "x"}]
    e = engine([rec("ஜல்லி", "Stones", cognates=cognates), rec("ஜல்லியடி", "X", "Tamil", "ஜல்லி"), rec("கல்", "Stone", cognates=cognates),
                rec("ஜல்லீ", "See", see="ஜல்லி")])
    assert {e.decide(w).label for w in ("ஜல்லி", "ஜல்லியடி", "ஜல்லீ")} == {Label.UNCLEAR}
    assert e.decide("கல்").label == Label.TAMIL
    (key, words, _), = e.grantha()
    assert (words, len(e.queue())) == (3, 1)
    e.review({"id": key, "label": "tamil", "reason": "x", "reviewer": "V", "date": "2026-12-24"})
    assert (e.decide("ஜல்லியடி").label, e.decide("ஜல்லீ").label, e.grantha()) == (Label.TAMIL, Label.TAMIL, [])


def test_loop_ends():
    e = engine([rec("அகம்", "House", "Tamil", "அகல்"), rec("அகல்", "Width", "Tamil", "அகம்")])
    assert {s.decision.label for s in e.all()} == {Label.UNCLEAR}


def test_one_review_settles_every_word_that_waits_for_the_root():
    e = engine([rec("அகம்", "House"), rec("அகத்தி", "A", "Tamil", "அகம்"), rec("அகலி", "B", "Tamil", "அகம்")])
    (key, words, _), *rest = e.queue()
    assert (words, rest) == (3, [])
    assert [s.headword for s in e.question(key).waiting] == ["அகத்தி", "அகலி"]
    review = {"id": key, "label": "tamil", "reason": "known root", "reviewer": "V", "date": "2026-12-23"}
    e.review(review)
    assert e.queue() == [] and e.decide("அகலி").senses[0].decision.evidence[-1].source == "Owner's review"
    e.review({**review, "label": "unclear"})
    assert len(e.queue()) == 1


def test_results_do_not_depend_on_order_or_on_partial_updates(real):
    ids = range(len(real.entries))
    before = {i: real._decide(i) for i in ids}
    keys = ["mtl:3040:மணி", "part:kāl", "which:அகம்"]
    reviews = [{"id": k, "label": "tamil", "reason": "test", "reviewer": "V", "date": "2026-12-23"} for k in keys]
    for r in reviews:
        real.review(r)
    partial = {i: real._decide(i) for i in ids}
    real._done.clear()
    assert partial == {i: real._decide(i) for i in reversed(ids)} != before
    for r in reviews:
        real.review({**r, "label": "unclear"})
    assert {i: real._decide(i) for i in ids} == before


def test_unknown_word():
    assert engine([rec("அகம்", "House")]).decide("கககக").label == Label.UNCLEAR


def test_api_review_is_appended(tmp_path):
    log = ReviewLog(tmp_path / "r" / "origin.jsonl")
    e = engine([rec("அகம்", "House"), rec("அகத்தி", "A", "Tamil", "அகம்")])
    api.app.dependency_overrides[api.get_origin] = lambda: (e, log)
    etymology = EtymologicalDictionary(tmp_path / "e.jsonl", lambda w: {"status": "Limit Exceeded"})
    api.app.dependency_overrides[api.get_etymology] = lambda: etymology
    try:
        c = TestClient(api.app)
        item = c.get("/origin/queue").json()["items"][0]
        question = c.get("/origin/question", params={"id": item["id"]}).json()
        assert (question["form"], question["word"], question["etymology"]) == ("அகம்", "அகம்", None)
        assert c.post("/origin/etymology", json={"word": "அகம்"}).status_code == 503
        assert c.post("/origin/etymology", json={"word": "அகம்&x=1"}).status_code == 422
        assert "app.js" in c.get("/").text and c.get("/app.js").status_code == 200
        body = {"id": item["id"], "label": "tamil", "reason": "x", "reviewer": "V"}
        assert c.post("/origin/reviews", json={**body, "id": "mtl:0:x"}).status_code == 404
        assert c.post("/origin/reviews", json={**body, "reason": " "}).status_code == 422
        assert c.post("/origin/reviews", json={**body, "label": "foreign_or_hybrid"}).status_code == 422
        assert c.get("/origin/queue").json()["unsettled"] == 2
        assert c.post("/origin/reviews", json=body).json()["unsettled"] == 0
        assert c.get("/origin/words/அகத்தி").json()["label"] == "tamil"
        assert c.get("/origin/words/அ ஆ").status_code == 422
        many = c.post("/origin/words", json={"words": ["அகத்தி", "அகத்தி", "ககக", "அ ஆ"]}).json()
        assert {w: x["label"] for w, x in many.items()} == {"அகத்தி": "tamil", "ககக": "unclear"}
        assert c.get("/origin/checks").json()["total"] == 0
    finally:
        api.app.dependency_overrides.clear()
    assert [json.loads(x)["label"] for x in log.path.read_text().splitlines()] == ["tamil"]


@pytest.fixture(scope="module")
def real():
    return OriginEngine.load(DATA / "dedr", DATA / "mtl", wiktionary=DATA / "wiktionary")


@pytest.mark.parametrize("word, label, source", [
    ("மீன்", Label.TAMIL, "DEDR"), ("அனல்", Label.TAMIL, "DEDR"), ("ஈழம்", Label.TAMIL, "DEDR"),
    ("காலம்", Label.FOREIGN, "Madras Tamil Lexicon"), ("உலகம்", Label.FOREIGN, "Madras Tamil Lexicon"),
    ("எலிப்பாஷாணம்", Label.HYBRID, "Madras Tamil Lexicon"),
])
def test_words_discussed_with_the_owner(real, word, label, source):
    r = real.decide(word)
    assert (r.label, r.senses[0].decision.evidence[0].source) == (label, source)


@pytest.mark.skipif(not shutil.which("flookup"), reason="needs foma")
def test_many_words_at_once_give_the_same_answers():
    e = engine([rec("காலம்", "Time", "Sanskrit", "kāla")])
    e.morph = ThamizhiMorph(DATA / "thamizhi-morph")
    words = ["காலத்தில்", "காலம்", "ககக"]
    assert e.decide_all(words) == [e.decide(w) for w in words]
    assert e.decide_all(words)[0].label == Label.FOREIGN
