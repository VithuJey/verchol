"""Madras Tamil Lexicon markup rules, on short synthetic entries."""

import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "extract_mtl", Path(__file__).resolve().parents[2] / "scripts" / "extract_mtl.py")
x = importlib.util.module_from_spec(spec)
spec.loader.exec_module(x)


def entry(head, rest):
    return x.parse_entry(f"<hw><tam>{head}</tam> <t>t</t></hw> , <i><pos>n</pos></i>. {rest}")


def test_unlabelled_italics_are_sanskrit_and_labels_are_kept():
    assert entry("அ", "< <i>xa</i>. Gloss")["origin"] == [{"language": "Sanskrit", "form": "xa"}]
    r = entry("அ", "perh. Port. <i>xa</i>. Gloss; <tam>அ</tam>.")
    assert (r["origin"][0]["language"], r["certainty"], r["gloss"]) == ("Portuguese", "doubtful", "Gloss")


def test_tamil_compound_with_shared_cognate():
    r = entry("அ", "< <tam>அக</tam> +. [K. M. <i>aa</i>.] 1. One. 2. Two.")
    assert r["origin"] == [{"language": "Tamil", "form": "அக"}] and r["compound"]
    assert [c["language"] for c in r["cognates"]] == ["Kannada", "Malayalam"]
    assert r["gloss"] == "One"


def test_first_sense_only():
    assert entry("அ", "1. cf. <i>xa</i>. One. 2. Two.")["sense_1_only"] == ["origin"]


def test_id_follows_the_last_origin_and_skips_reduplication():
    rs = [entry("அக", "< <tam>அகம்</tam> +. A."), entry("அப", "redupl. of <tam>பற-</tam>. B."),
          entry("அச", "< id. +. C."), entry("கச", "< id. D.")]
    assert x.resolve_ids(rs) == 0
    assert rs[2]["origin"] == [{"language": "Tamil", "form": "அகம்", "via_id": True, "id_gap": True}]
    assert rs[3]["origin"][0]["id_suspect"]
