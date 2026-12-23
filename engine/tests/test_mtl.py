"""Madras Tamil Lexicon lookup: reports, never scores. Records are made up."""

from verchol.classify import evaluate
from verchol.ingest import lexeme_from_dict
from verchol.mtl import MtlLexicon
from verchol.store import GraphStore


def rec(head, language=None, form="", certainty="certain", **more):
    origin = {"certainty": certainty, "origin": [{"language": language, "form": form}]} if language else {}
    return {"headword": head, **origin, **more}


LEX = MtlLexicon([
    rec("அக¹-தல்"), rec("அக²", "Sanskrit", "xa", non_tamil=True),
    rec("அகல்", "Tamil", "அக¹-"), rec("அகவை", "Tamil", "அக¹-", "doubtful"),
    rec("அகநகர்", "Tamil", "அக²", compound=True),
])
RAW = {"id": "T-1", "form": "அககள்", "inflections": ["-கள்"], "hypotheses": [{"rank": 1, "root": "அக"}]}


def test_every_homonym_is_reported_and_none_is_picked():
    assert LEX.flags(lexeme_from_dict(RAW))[1][:2] == (
        "MTL:அக¹-தல்: no origin given", "MTL:அக²: certain Sanskrit xa [marked non-Tamil]")


def test_homonymous_roots_stay_apart_and_doubtful_words_are_left_out():
    assert LEX.sharing_root("அக-") == {"அக¹-": ["அகல்"], "அக²": ["அகநகர்"]}


def test_missing_word_is_flagged():
    raw = {**RAW, "form": "ஊஊ", "hypotheses": [{"rank": 1, "root": "ஊஊ"}]}
    assert LEX.flags(lexeme_from_dict(raw))[1] == ("MTL_NOT_FOUND", "MTL_SHARING_ROOT:none")


def test_store_adds_the_report_and_changes_no_result(seed_rows):
    for raw in seed_rows.values():
        plain = evaluate(lexeme_from_dict(raw))
        with_mtl = GraphStore(mtl=LEX).ingest(raw)
        for a, b in zip(plain, with_mtl, strict=True):
            assert (a.gates, a.score, a.tag, a.queue) == (b.gates, b.score, b.tag, b.queue)
            assert any(r.startswith("MTL") for r in b.reasons)
