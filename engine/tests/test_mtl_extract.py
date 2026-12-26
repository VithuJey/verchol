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


def test_short_later_meanings_are_kept():
    assert entry("அ", "1. One; <tam>அ</tam>. 2. Joy; <tam>அ</tam>. 3. See <tam>அ</tam>. 4. The 7th <tam>அ</tam>. 5. Ox.")["more"] == "Joy; Ox"


def test_first_sense_only():
    assert entry("அ", "1. cf. <i>xa</i>. One. 2. Two.")["sense_1_only"] == ["origin"]


def test_id_follows_the_last_origin_and_skips_reduplication():
    rs = [entry("அக", "< <tam>அகம்</tam> +. A."), entry("அப", "redupl. of <tam>பற-</tam>. B."),
          entry("அச", "< id. +. C."), entry("கச", "< id. D.")]
    assert x.resolve_ids(rs) == 0
    assert rs[2]["origin"] == [{"language": "Tamil", "form": "அகம்", "via_id": True, "id_gap": True}]
    assert rs[3]["origin"][0]["id_suspect"]


def test_asterisk_marks_non_tamil_words_and_is_not_dropped():
    page = ('<div>\n <span class="new_p">*<hw><tam>அ</tam> <t>a</t></hw> , < <i>xa</i>. A.</span> </div>'
            "<div> <hw><tam>ஆ</tam> <t>ā</t></hw> . B.</span> </div>")
    found = [x.parse_entry(e) for e in x.split_entries(page)]
    assert [(r["headword"], r.get("non_tamil", False)) for r in found] == [("அ", True), ("ஆ", False)]


def test_id_without_its_period_and_shared_italics():
    assert entry("அ", "< id +. A.")["origin"] == [{"id": True}]
    r = x.parse_entry("<hw><tam>அ</tam> <t>a</t></hw> , < <i>xa. n</i>. A.")
    assert (r["origin"][0]["form"], r["pos"]) == ("xa", "n")


def test_rare_parts_of_speech_do_not_hide_the_origin():
    def after(rest):
        return x.parse_entry(f"<hw><tam>அ</tam> <t>t</t></hw> , {rest}")

    r = after("<i>interrog. pron</i>. < <tam>யா²</tam>. [K. <i>aa</i>.] Who; <tam>அ</tam>.")
    assert (r["pos"], r["origin"], r["gloss"]) == ("interrog. pron", [{"language": "Tamil", "form": "யா²"}], "Who")
    assert after("4 <i>v. intr</i>. < <tam>அ</tam>. To bud")["pos"] == "4 v. intr"
    assert after("<i><pos>v. intr</pos></i>. <, <tam>அ¹</tam> + <tam>ஆ</tam>. To be")["compound"]
    assert "pos" not in after("<i>Colloq</i>. Gloss")
