"""Tier A lookup. The DEDR records here are synthetic: fake entry ids and languages."""

from conftest import SEED, word
from verchol import evaluate, lexeme_from_dict
from verchol.dedr import DedrLexicon
from verchol.store import GraphStore
from verchol.translit import translit


def record(entry, tamil, *others):
    forms = [{"language": "Tamil", "branch": "South", "form": tamil}]
    forms += [{"language": l, "branch": "South", "form": "x"} for l in others]
    return {"entry": entry, "forms": forms}


def raw_word(**hyp):
    raw = word()
    raw["hypotheses"][0].update({"cognates": [], **hyp})
    return raw


def test_translit():
    assert translit("கடல்") == "kaṭal"
    assert translit("நீர்") == "nīr"
    assert translit("பொள்") == "poḷ"
    assert translit("பூசை") == "pūcai"


def test_single_match_supplies_cognates_with_citation():
    lex = DedrLexicon([record("TEST-1", "col", "Lang-A", "Lang-B")])
    ev, flags = lex.apply(lexeme_from_dict(raw_word()))
    assert flags == {1: "DEDR:TEST-1"}
    assert [c.citation.source for c in ev.hypotheses[0].cognates] == ["DEDR TEST-1"] * 2
    assert evaluate(ev)[0].gates.t_a == 1


def test_homonyms_are_flagged_not_chosen_unless_pinned():
    lex = DedrLexicon([record("TEST-1", "col", "Lang-A"), record("TEST-2", "col", "Lang-B", "Lang-C")])
    ev, flags = lex.apply(lexeme_from_dict(raw_word()))
    assert flags == {1: "DEDR_AMBIGUOUS:TEST-1,TEST-2"}
    assert ev.hypotheses[0].cognates == ()
    ev, flags = lex.apply(lexeme_from_dict(raw_word(dedr_entry="TEST-2")))
    assert flags == {1: "DEDR:TEST-2"} and len(ev.hypotheses[0].cognates) == 2


def test_store_applies_lookup_and_keeps_raw_evidence():
    store = GraphStore(dedr=DedrLexicon([record("TEST-1", "col", "Lang-A", "Lang-B")]))
    raw = raw_word()
    assert "DEDR:TEST-1" in store.ingest(raw)[0].reasons
    assert store.re_evaluate("X")[0].gates.t_a == 1
    assert store.node("Lexeme:X")["evidence"]["hypotheses"][0]["cognates"] == []


def test_missing_root_keeps_supplied_cognates():
    lex = DedrLexicon([record("TEST-1", "other", "Lang-A")])
    ev, flags = lex.apply(lexeme_from_dict(word()))
    assert flags == {1: "DEDR_NOT_FOUND"} and len(ev.hypotheses[0].cognates) == 2


def test_doubtful_forms_and_appendix_groups_are_not_cognates():
    r = record("TEST-1", "col", "Lang-A", "Lang-B")
    r["forms"][2]["doubtful"] = True
    ev, _ = DedrLexicon([r]).apply(lexeme_from_dict(raw_word()))
    assert [c.language for c in ev.hypotheses[0].cognates] == ["Lang-A"]

    loan = record("App. TEST", "col", "Lang-A", "Lang-B") | {"appendix": True}
    ev, flags = DedrLexicon([loan]).apply(lexeme_from_dict(raw_word()))
    assert flags == {1: "DEDR_NON_DRAVIDIAN:App. TEST"}
    assert ev.hypotheses[0].cognates == ()


def test_dedr_spelling_of_zha():
    assert DedrLexicon([record("TEST-1", "var\u0324i", "Lang-A")]).find("வழி") == ["TEST-1"]


def test_benchmarks_hold_with_real_dedr(seed_rows):
    """The extracted dictionary must not move any benchmark (CLAUDE.md, rule 6)."""
    lex = DedrLexicon.load(SEED.parents[1] / "dedr")
    assert len(lex.entries) == 5626
    for raw in seed_rows.values():
        ev = lexeme_from_dict(raw)
        looked_up, _ = lex.apply(ev)
        before, after = evaluate(ev), evaluate(looked_up)
        assert [(r.tag, r.queue, r.score) for r in after] == [(r.tag, r.queue, r.score) for r in before]
