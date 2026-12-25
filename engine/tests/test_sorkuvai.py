"""Etymological Dictionary lookup (D-19). The answers are made up in the site's format."""

import pytest

from verchol.sorkuvai import EtymologicalDictionary, Entry, Unavailable

ANSWER = {"status": "Success", "list2": [{"list": [
    "<b style='x'>அகம்1</b><BR>agam,<BR>பெ.(n.)<BR><BR>1. வீடு;<BR>house, home.<BR>[அக → அகம்.]<BR>",
    "<b>அகம்2</b><BR>agam,<BR>பெ.(n.)<BR>[Skt. x → அகம்]<BR>", "<b>அகம்3</b><BR>agam,<BR>sin [see p. 4]<BR>"]}]}


def test_entries_are_read_and_asked_for_once(tmp_path):
    asked = []
    d = EtymologicalDictionary(tmp_path / "x" / "c.jsonl", lambda w: asked.append(w) or ANSWER)
    want = [Entry("அகம்1", "house, home", "அக → அகம்."), Entry("அகம்2", "", "Skt. x → அகம்"), Entry("அகம்3", "sin [see p. 4]", "")]
    assert d.known("அகம்") is None
    assert d.look_up("அகம்") == d.look_up("அகம்") == want
    assert EtymologicalDictionary(tmp_path / "x" / "c.jsonl").known("அகம்") == want
    assert asked == ["அகம்"]


def test_a_reference_is_followed_and_both_answers_are_kept(tmp_path):
    see = {"status": "Success", "list2": [{"list": ["<b>குடி1</b><BR>x,<BR>பெ.(n.)<BR>அகம்1 பார்க்க;see agam<BR>"]}]}
    asked = []
    d = EtymologicalDictionary(tmp_path / "c.jsonl", lambda w: asked.append(w) or (ANSWER if w == "அகம்" else see))
    assert d.look_up("குடி") == [Entry("அகம்1", "house, home", "அக → அகம்.")] == d.known("குடி") == dict(d.all())["குடி"]
    d = EtymologicalDictionary(tmp_path / "d.jsonl", lambda w: see if w == "குடி" else {"status": "Limit Exceeded"})
    assert d.look_up("குடி") == [Entry("குடி1", "", "", see="அகம்1")]  # still answers
    assert asked == ["குடி", "அகம்"]


def test_a_missing_word_is_kept_but_a_failure_is_not(tmp_path):
    d = EtymologicalDictionary(tmp_path / "c.jsonl", lambda w: {"status": "No Result Found"})
    assert d.look_up("அ") == [] == d.known("அ")
    for fetch in (lambda w: {"status": "Limit Exceeded"}, lambda w: {}, lambda w: (_ for _ in ()).throw(OSError())):
        d = EtymologicalDictionary(tmp_path / "e.jsonl", fetch)
        with pytest.raises(Unavailable):
            d.look_up("அ")
        assert d.known("அ") is None
