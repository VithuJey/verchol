import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from verchol.dedr import DedrLexicon
from verchol.endings import strip
from verchol.mtl import MtlLexicon
from verchol.origin import OriginEngine
from verchol.sorkuvai import Entry, EtymologicalDictionary, follow, parse, view
from verchol.translit import translit
from verchol.wiktionary import Wiktionary

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def script(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_add_missing_keeps_what_is_there_and_adds_the_rest(tmp_path):
    add_missing, log = script("pull_reviews").add_missing, tmp_path / "x" / "origin.jsonl"
    a, b = {"id": "mtl:1:அ", "label": "tamil"}, {"id": "mtl:1:அ", "label": "unclear"}
    assert add_missing(log, [a, b, a]) == 3  # decided, withdrawn, decided again
    assert add_missing(log, [a, b, a, b]) == 1
    assert [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()] == [a, b, a, b]


def test_shard_is_fnv1a():
    assert script("build_site").shard("a", 2**32) == 0xE40C292C  # published test vector


def test_every_listed_item_has_a_question(tmp_path):
    site = script("build_site")
    r = {"headword": "அகம்", "translit": "akam", "url": "https://x/?page=900", "gloss": "X"}
    engine = OriginEngine(MtlLexicon([r]), DedrLexicon([]))
    site.build(engine, EtymologicalDictionary(tmp_path / "none"), tmp_path / "out")
    data = tmp_path / "out" / "data"
    items = json.loads((data / "queue.json").read_text(encoding="utf-8"))
    assert items
    for x in items:
        shard = data / "questions" / f"{site.shard(x['id'], site.FILES['questions'])}.json"
        assert json.loads(shard.read_text(encoding="utf-8"))[x["id"]]["form"] == x["form"]


ROOT = SCRIPTS.parent


def in_node(code, given, module=ROOT / "netlify" / "words.js"):
    """Run JavaScript on a module, netlify/words.js by default; the result is what it writes."""
    if not (node := shutil.which("node")):
        pytest.skip("needs Node.js")
    source = f"""import {{ readFileSync }} from "node:fs";
        import * as words from {json.dumps(module.as_uri())};
        const given = JSON.parse(readFileSync(0, "utf8"));
        process.stdout.write(JSON.stringify(await ({code})(words, given)));"""
    done = subprocess.run([node, "--input-type=module", "-e", source], input=json.dumps(given), capture_output=True,
                          text=True, encoding="utf-8", check=True)
    return json.loads(done.stdout)


def test_the_browser_removes_the_same_endings():
    """words.txt: 400 words from Tamil Wikipedia's running text, then joined words (D-26)."""
    engine = OriginEngine(MtlLexicon.load(ROOT / "data" / "mtl"), DedrLexicon([]))
    words = (Path(__file__).parent / "words.txt").read_text(encoding="utf-8").split()
    here = [strip(translit(w), lambda s, kind: (s, kind) in engine.kinds) for w in words]
    there = in_node("""(w, g) => { const kinds = new Set(g.kinds); const strip = w.stripper(g.rules);
        return g.words.map((x) => strip(w.translit(x, g.rules.translit), (s, k) => kinds.has(s + " " + k))); }""",
        {"rules": script("build_site").rules(), "kinds": [" ".join(k) for k in engine.kinds], "words": words})
    assert sum(1 for x in here if x) > 200
    assert [set(map(tuple, x)) for x in there] == [set(x) for x in here]


def rec(page, head, gloss, language=None):
    r = {"headword": head, "translit": translit(head.split("-")[0].rstrip("¹²")), "gloss": gloss, "url": f"https://x/?page={page}"}
    return r | ({"certainty": "certain", "origin": [{"language": language, "form": "x"}]} if language else {})


def test_the_browser_gives_the_same_labels(tmp_path):
    dedr = [{"entry": str(n), "url": "u", "forms": [{"language": "Tamil", "form": form, "gloss": gloss}]}
            for n, form, gloss in ((1, "pūcai", "cat"), (2, "vāṅku", "to buy"), (3, "maram", "tree"), (4, "iṟakkai", "wing"), (5, "ciṟiya", "small"), (6, "maḻai", "rain"), (7, "naṭai", "walk"))]
    wiktionary = [{"word": "பஸ்", "pos": "noun", "gloss": "bus", "etymology": "Borrowed from English bus.", "url": "u"},
                  {"word": "படம்", "pos": "noun", "gloss": "picture", "etymology": "From மரம்.", "url": "u"}]
    school = EtymologicalDictionary(tmp_path / "e.jsonl")
    school.keep("படம்", [Entry("படம்", "cloth", "பட்டம் → படம்")])
    engine = OriginEngine(MtlLexicon([
        rec(900, "பூசை¹", "Cat"), rec(900, "பூசை²", "Worship", "Sanskrit"), rec(901, "காலம்", "Time", "Sanskrit"),
        rec(902, "வாங்கு-தல்", "To buy"), rec(902, "வாங்கு", "Bench", "Portuguese"), rec(903, "மரம்", "Tree"),
        rec(904, "அகம்", "House"), rec(905, "இறக்கை", "Wing"),
        rec(906, "மழை", "Rain"), rec(907, "நடை", "Walk"), rec(908, "காலை", "Time", "Sanskrit"),
        rec(909, "படம்¹", "Cloth", "Sanskrit") | {"more": "Picture"}, rec(909, "படம்²", "Hood", "Sanskrit")]),
        DedrLexicon(dedr), None, (), Wiktionary(wiktionary), school)
    words = "பூசைகள் பூசை காலத்தில் காலம் வாங்கு வாங்கினான் வாங்குகள் மரங்களை அகம் அகத்தில் ஜகம் கிகி ரோட்டரி ரக்கை டமாலென்று யும் யோசிக்க சிறிய மழைக்காலம் காலைநடை மரக்காலம் மரமென்று படம் படத்தில் மரப்படம்".split()
    there = in_node("(w, g) => g.words.map(w.reader(g.index))", {"index": script("build_site").text_index(engine), "words": words})
    here = [engine.decide(w) for w in words]
    assert [x["label"] for x in there] == [r.label.value for r in here]
    assert {r.label.value for r in here} == {"by_meaning", "foreign", "tamil", "unclear", "hybrid", "contested"}
    assert there[2]["language"] == "Sanskrit" and there[2]["source"] == "Madras Tamil Lexicon"


def test_only_a_confirmed_usual_meaning_decides():
    """D-31: ஒரு¹ is "sheep"; தமிழர், a loan for "tumbler", is usually the plural of தமிழன்."""
    records = [rec(901, "ஒரு¹", "Sheep"), rec(901, "ஒரு²", "Single"), rec(902, "தமிழர்", "Tumbler", "English"), rec(902, "தமிழன்", "A Tamil"),
               rec(903, "கூறி", "Rock-cod", "Sanskrit"), rec(903, "கூறு-தல்", "To say")]
    dedr = [{"entry": "1", "url": "u", "forms": [{"language": "Tamil", "form": f, "gloss": g} for f, g in (
        ("oru", "single"), ("tamiḻaṉ", "a tamil"), ("kūṟu", "to say"))]}]
    words = "ஒரு தமிழர் தமிழர்கள் கூறி கூறிக் கூறினார்".split()

    def labels(confirmed):
        usual = [{"word": w, "is": i, "confirmed": confirmed} for w, i in (
            ("ஒரு", "mtl:901:ஒரு²"), ("தமிழர்", "mtl:902:தமிழன்"), ("கூறி", "mtl:903:கூறு-தல்"))]
        engine = OriginEngine(MtlLexicon(records), DedrLexicon(dedr), usual=usual)
        there = in_node("(w, g) => g.words.map(w.reader(g.index)).map((r) => r.label)",
                        {"index": script("build_site").text_index(engine), "words": words})
        assert there == [engine.decide(w).label.value for w in words]
        return there

    assert labels("") == ["unclear", "foreign", "foreign", "foreign", "by_meaning", "tamil"]
    assert labels("2026-12-24") == ["tamil"] * 6


def test_the_browser_reads_the_etymological_dictionary_the_same():
    """D-27. Made up in the site's format, except the derivations."""
    text = "<b>{}</b><sup>1</sup><BR>x,<BR>பெ.(n.)<BR>cloud, sky. <BR>&nbsp;<q>q</q>(அ);<BR>[{}]<BR>"
    origins = {"Skt. {} → த. தியானம்.": "loan", "த. தளம் → வ. தல.": "lent", "அதிகாரி → Skt. adhikärin.": "lent",
               "முகு → முகம் (வே.க).": "tamil", "தூர் → தூரி → தூரிகை (வ.மொ.வ.).": "tamil", "நுனி -→ நுதி → துதி (த.வ.65)--;": "tamil",
               "சில் → சின்ன Skt. chinnam": "", "வெகு → வெகு-த்தல்": "", "கருடன்1 → கருடன்2.": "", "see = p. 4": ""}
    head = "<b>ஆயுதம்</b><sup>1</sup>āyudam,<BR>பெ. (n.)<BR><BR>"
    extra = [head + "ஆய்தம்2 பார்க்க;see āydam2<BR><BR>",
             head + "வேலமரம்;<BR>tree-Acacia. <Italics>(சா.அக);</Italics>.<BR><BR>2. படை <Italics>(பி.);</Italics> weapon, arms<BR><BR>ம. ஆயுதம்; Skt. ayudha.<BR>"
             "[ஆய் → ஆயுதம்.]<BR><BR>ஆய்தல் = நுணுகுதல், சிறுத்தல், கூர்மையாதல்.<BR>", head + "(aux.)<BR>[அ → ஆ]<BR>அமிழ்து பார்க்க;see amildu, and more.<BR>"]
    answer = {"list2": [{"list": extra + [text.format("மேகம்", o) for o in origins] + [text.format("அகம்1௦akam,", "")] * 2}]}
    here = [vars(e) for e in parse(answer)]
    page = ROOT / "engine" / "verchol" / "page" / "sorkuvai.js"
    there = in_node("(m, a) => m.parse(a).map((e) => [e, m.view(e.origin)])", answer, page)
    assert [e for e, _ in there] == here
    none = {"more": "", "see": "", "why": ""}
    assert here[:3] == [
        {"headword": "ஆயுதம்1", "meaning": "", "origin": "", **none, "see": "ஆய்தம்2"},
        {"headword": "ஆயுதம்1", "meaning": "tree-Acacia", "origin": "ஆய் → ஆயுதம்.", "more": "weapon, arms", "see": "",
         "why": "ஆய்தல் = நுணுகுதல், சிறுத்தல், கூர்மையாதல்."},
        {"headword": "ஆயுதம்1", "meaning": "", "origin": "அ → ஆ", **none}]
    here, there = here[3:], there[3:]
    assert here[0] == {"headword": "மேகம்1", "meaning": "cloud, sky", "origin": "Skt. → த. தியானம்.", **none}
    assert here[-1]["headword"] == "அகம்10" and len(here) == len(origins) + 1
    assert [v for _, v in there][:-1] == list(origins.values())
    assert [v for _, v in there] == [view(e["origin"]) for e in here]


def test_a_word_the_etymological_dictionary_lacks():
    """Its site then sends an empty text in place of the list."""
    page = ROOT / "engine" / "verchol" / "page" / "sorkuvai.js"
    answer = {"status": "No Result Found", "list2": ""}
    assert in_node("(m, a) => m.parse(a)", answer, page) == parse(answer) == []


def test_an_entry_that_sends_the_reader_to_another():
    """D-32, as follow() in sorkuvai.py."""
    page = ROOT / "engine" / "verchol" / "page" / "sorkuvai.js"
    see, other = [Entry("ஆயுதம்1", "", "", see="ஆய்தம்2"), Entry("ஆயுதம்2", "tree", "")], [
        Entry("ஆய்தம்1", "letter", "x"), Entry("ஆய்தம்2", "knife", "ஆ → ஆய் → ஆய்தம்.", "weapon, arms")]
    want = [other[1], see[1]]
    assert follow(see, {"ஆய்தம்": other}.get) == want and follow(see, {}.get) == see
    got = in_node("async (m, g) => [await m.follow(g.see, async () => g.other), await m.follow(g.see, async () => { throw Error() })]",
                  {"see": [vars(e) for e in see], "other": [vars(e) for e in other]}, page)
    assert got == [[vars(e) for e in want], [vars(e) for e in see]]


def test_the_steps_of_a_derivation():
    page = ROOT / "engine" / "verchol" / "page" / "sorkuvai.js"
    cases = [["ஆ → ஆய் → ஆய்தம்.", "ஆய்தம்"], ["புல் → புள். பொத்து → பொத்தகம் = சுவடி. (வே.க.3) பொத்தகம் → புத்தகம்", "புத்தகம்"],
             ["Skt. stuti → த. துதி", "துதி"], ["அகம்+காரம்=அகங்காரம்→அகம்.", "அகங்காரம்"], ["ஆடு + அம்", "ஆடம்"]]
    assert in_node("(m, c) => c.map((x) => m.chain(...x))", cases, page) == [
        ["ஆ", "ஆய்", "ஆய்தம்"], ["பொத்தகம்", "புத்தகம்"], ["Skt. stuti", "துதி"], [], []]


def test_a_live_answer_can_make_a_loan_contested():
    """D-29, for words whose answer is not kept: as OriginEngine._contest."""
    page = ROOT / "engine" / "verchol" / "page" / "sorkuvai.js"
    sense = {"headword": "படம்¹", "gloss": "Cloth", "decision": {"label": "foreign", "evidence": [{"source": "Madras Tamil Lexicon"}]}}
    answers = [["பட்டம் → படம்", "cloth"], ["பட்டம் → படம்", "instep"], ["Skt. x → த. படம்", "cloth"], ["கடம் → படம்", "cloth"]]
    got = in_node("""(m, g) => g.answers.map(([origin, meaning]) => m.contest(g.sense, [{ headword: "படம்1", meaning, origin }],
        (w) => (w === "கடம்" ? "foreign" : "unclear")))""", {"sense": sense, "answers": answers}, page)
    assert [bool(x) for x in got] == [True, False, False, False]
    assert got[0]["decision"]["label"] == "contested" and got[0]["also"][0]["says"] == "cloth: பட்டம் → படம்"


def test_a_live_answer_is_kept_for_a_day(tmp_path):
    """D-33: the dictionary's site is asked once, by any tab; a failure is not kept."""
    for path in ("netlify/snapshot.js", "netlify/words.js", "engine/verchol/page/sorkuvai.js"):
        shutil.copy(ROOT / path, tmp_path)
    (tmp_path / "package.json").write_text('{"type": "module"}')
    engine = OriginEngine(MtlLexicon([rec(901, "காலம்", "Time", "Sanskrit")]), DedrLexicon([]))
    index = {"questions": 1, "words": 1, "etymology": 1}
    words = {"காலம்": {"word": "காலம்", "label": "foreign", "note": "", "senses": [{"id": "x", "headword": "காலம்", "gloss": "Time", "verb": False,
             "decision": {"label": "foreign", "language": "Sanskrit", "parts": [], "evidence": []}}]}}
    given = {"files": {"data/index.json": index, "data/words/0.json": words, "data/etymology/0.json": {},
                       "data/text.json": script("build_site").text_index(engine)},
             "answer": {"status": "Success", "list2": [{"list": ["<b>காலம்</b>kālam,<BR>பெ.(n.)<BR>time<BR>[கால் → காலம்]<BR>"]}]}}
    got = in_node("""async (_, g) => {
        const kept = new Map(), log = []; let asked = 0, limit = true, now = 1e12;
        Date.now = () => now;
        globalThis.localStorage = { getItem: (k) => kept.get(k) ?? null, setItem: (k, v) => kept.set(k, v) };
        globalThis.fetch = async (url) => ({ ok: true, json: async () => g.files[url] ?? (asked++, limit ? { status: "Limit Exceeded" } : g.answer) });
        const tab = async (n) => {
            await import(MODULE + "?" + n);
            const before = asked, label = async () => (await globalThis.verchol.call("origin/words", { words: ["காலம்"] }))["காலம்"].label;
            const first = await label();
            const says = await globalThis.verchol.call("origin/etymology", { word: "காலம்" }).then((x) => x.length, () => "failed");
            log.push([first, says, await label(), asked - before]);
        };
        await tab(1); limit = false; await tab(2); await tab(3); now += 864e5; await tab(4);
        return log; }""".replace("MODULE", json.dumps((tmp_path / "snapshot.js").as_uri())), given)
    assert got == [["foreign", "failed", "foreign", 1], ["foreign", 1, "contested", 1], ["contested", 1, "contested", 0], ["foreign", 1, "contested", 1]]


def test_a_word_that_is_partly_a_loan_can_be_contested():
    """D-35: only if the whole is derived and not put together from parts; the engine and the browser agree."""
    records = [rec(901, "பெரு-மை", "Bigness", "Tamil"), rec(902, "மிதம்", "Moderation", "Sanskrit"), rec(903, "நகரம்", "City", "Sanskrit"),
               rec(904, "பெருமிதம்", "Maximum limit") | {"more": "Greatness; Joy"}, rec(905, "பெருநகரம்", "Metropolis"),
               rec(906, "மலை", "Hill", "Sanskrit"), rec(907, "பெருமலை", "Mount")]
    for r, roman in ((records[3], "peru-mitam"), (records[4], "peru-nakaram"), (records[6], "peru-malai")):
        r |= {"translit": roman, "certainty": "certain", "compound": True, "last_part_omitted": True,
              "origin": [{"language": "Tamil", "form": "பெரு-மை"}]}
    records[0]["origin"] = [{"language": "Tamil", "form": "பெரு"}]
    school = {"பெருமிதம்": [Entry("பெருமிதம்", "maximum limit", "பெரு(மை) → பெருமிதம்")],
              "பெருநகரம்": [Entry("பெருநகரம்", "metropolis", "பெரு + நகரம் → பெருநகரம்")],
              "பெருமலை": [Entry("பெருமலை", "mount", "பெரு = பெரிய. மல் → மலை")]}

    class Kept:
        def all(self):
            return school.items()
    usual = [{"word": "பெருமிதம்", "is": "mtl:904:பெருமிதம்", "sense": "Joy", "confirmed": "2026-12-26"}]
    plain, engine = (OriginEngine(MtlLexicon(records), DedrLexicon([]), school=s, usual=usual) for s in (None, Kept()))
    page = ROOT / "engine" / "verchol" / "page" / "sorkuvai.js"
    for word, label in (("பெருமிதம்", "contested"), ("பெருநகரம்", "hybrid"), ("பெருமலை", "hybrid")):
        s = plain.decide(word).senses[0]
        assert s.decision.label.value == "hybrid"
        assert engine.decide(word).label.value == label
        got = in_node("(m, g) => m.contest(g.sense, g.entries, (w) => (['நகரம்', 'மலை'].includes(w) ? 'foreign' : 'unclear'))",
                      {"sense": script("build_site").sense(s), "entries": [vars(e) for e in school[word]]}, page)
        assert bool(got) == (label == "contested")
    s = engine.decide("பெருமிதம்").senses[0]
    assert (s.gloss, s.more, s.usual, [p.form for p in s.decision.parts]) == ("Maximum limit", "Greatness; Joy", "Joy", ["பெரு-மை", "மிதம்"])
