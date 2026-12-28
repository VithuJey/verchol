"""DEDR markup rules, on short synthetic entries (made-up forms)."""

import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "extract_dedr", Path(__file__).resolve().parents[2] / "scripts" / "extract_dedr.py")
x = importlib.util.module_from_spec(spec)
spec.loader.exec_module(x)


def forms(markup):
    return [(f["language"], f["form"], f.get("doubtful", False)) for f in x.parse_entry(markup)]


def test_forms_doubt_and_indo_aryan_note():
    assert forms("<b><i>Ta.</i> aa (aa-pp-), bb</b> who? <b>cc</b> x. ? <b><i>Ma.</i> dd</b> y. "
                 "/ Cf. Skt. <b>ee</b>. DED 1.") == [
        ("Tamil", "aa", False), ("Tamil", "bb", False), ("Tamil", "cc", False), ("Malayalam", "dd", True)]


def test_alternatives_with_slash_do_not_end_the_entry():
    assert [f[1] for f in forms("<b><i>Ta.</i> aa/bb</b> (before consonant)/<b>cc</b> x.")] == ["aa", "bb", "cc"]


def test_siglum_without_italics_is_not_credited_to_previous_language():
    assert forms("<b><i>Nk.</i> aa</b> x. ? Go. (Mu.) <b>bb</b> y. <b>Tu. cc</b> z.") == [
        ("Naikṛi", "aa", False), ("Gondi", "bb", True), ("Tulu", "cc", False)]


def test_cross_reference_is_left_out():
    assert forms("<b><i>Pa.</i> aa</b> x. Cf. 984 Ta. <b>bb</b>. DED 2.") == [("Parji", "aa", False)]


def test_optional_phoneme_and_either_length():
    assert x.variants("k(r)uḷḷu") == ["kruḷḷu", "kuḷḷu"]
    assert x.variants("vār(u)") == ["vāru", "vār"]
    assert x.variants("amakĭ̄re") == ["amakīre", "amakire"]


def test_unclosed_bracket_does_not_swallow_next_language():
    assert forms("<b><i>Pa.</i> aa (<i>pl.</i></b> x. <i><b>Ga.</b></i> (S.) <b>bb</b> y.") == [
        ("Parji", "aa", False), ("Gadba", "bb", False)]


def test_meanings_and_indo_aryan_note_are_kept():
    found, note = x.parse("<b><i>Ta.</i> aa, bb</b> tree, <i>Xus yus</i>; <b>cc</b> to run. <b><i>Ma.</i> dd</b> id. "
                          "/ Cf. Skt. <b>ee-</b> tree; Turner, no. 1. DED 1.")
    assert [(f["form"], f["gloss"]) for f in found] == [
        ("aa", "tree, Xus yus"), ("bb", "tree, Xus yus"), ("cc", "to run"), ("dd", "id")]
    assert note == "Cf. Skt. ee- tree; Turner, no. 1"


def test_same_as_another_form_when_it_is_a_noun():
    """"uruvam = uru n." (DEDR 657): only a pointer to a form the entry already has."""
    found = x.parse_entry("<b><i>Ta.</i> aa</b> to run; <i><b>n.</b></i> race; <b>bb = aa <i>n.</i>; cc</b> path.")
    assert [(f["form"], f["gloss"]) for f in found] == [
        ("aa", "to run; n. race"), ("bb", "= aa n"), ("cc", "path")]


def test_letters_named_from_the_printed_book():
    assert forms("<b><i>To.</i> a<at>Q</at>a, b<at>~</at></b> x.") == [("Toda", "aθa", False), ("Toda", "b\ufffd", False)]


def test_groups_copied_from_the_printed_book():
    got = {n: [(f["language"], f["form"], f["gloss"]) for f in x.parse_entry(m)] for n, (_, m) in x.PRINTED.items()}
    assert got["1119"] == [("Tamil", "kaṭalāṭi", "Achyranthes aspera"), ("Malayalam", "kaṭalāṭi", "id")]
    assert got["3993"] == [("Kota", "palc", "Hypericum mysorense"), ("Toda", "paṟc", "id")]
    assert got["4055"][0] == ("Tamil", "pācam", "eye of a needle, sewing, thread")
    assert [f[1] for f in got["4453"]] == ["pogaḍe", "pagaḍe", "pogaḍa"]
