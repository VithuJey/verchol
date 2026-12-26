"""Write the review page and all of the engine's results as plain files, for a host without Python.

    python scripts/build_site.py dist

Needs nothing but Python. The page asks netlify/snapshot.js instead of the engine. A decision made
on the site shows its effect on other words the next time this runs (see scripts/pull_reviews.py).
"""

from __future__ import annotations

import json
import shutil
import sys
from collections.abc import Iterable
from dataclasses import asdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from verchol import endings, translit  # noqa: E402
from verchol.origin import (  # noqa: E402
    _FINALS, _INITIALS, FIRST, GRANTHA, SIGN, SOUND, Decision, Label, OriginEngine, Sense, _Entry, bare_stem)
from verchol.reviews import ReviewLog  # noqa: E402
from verchol.sorkuvai import EtymologicalDictionary  # noqa: E402

FILES = {"words": 1024, "questions": 512, "etymology": 64}


def shard(key: str, count: int) -> int:
    """FNV-1a of the UTF-8 bytes, as in netlify/snapshot.js."""
    h = 0x811C9DC5
    for byte in key.encode():
        h = (h ^ byte) * 0x01000193 & 0xFFFFFFFF
    return h % count


def write(path: Path, content: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def decision(d: Decision) -> dict[str, Any]:
    out = asdict(d)
    del out["waits_for"]
    return out


def sense(s: Sense) -> dict[str, Any]:
    return {"id": s.id, "headword": s.headword, "gloss": s.gloss, "decision": decision(s.decision),
            **({"more": s.more} if s.more else {}), **({"usual": s.usual} if s.usual else {}),
            **({"also": [asdict(e) for e in s.also]} if s.also else {}),
            **({"other": [asdict(e) for e in s.other]} if s.other else {})}


def short(s: Sense) -> dict[str, Any]:
    """Enough for the list of words that use a root."""
    return {"id": s.id, "headword": s.headword, "gloss": s.gloss,
            "decision": {"label": s.decision.label, "parts": [asdict(p) for p in s.decision.parts]}}


def write_shards(folder: Path, count: int, records: Iterable[tuple[str, Any]]) -> int:
    shards: list[dict[str, Any]] = [{} for _ in range(count)]
    n = 0
    for key, record in records:
        shards[shard(key, count)][key] = record
        n += 1
    for i, content in enumerate(shards):
        write(folder / f"{i}.json", content)
    return n


def rules() -> dict[str, Any]:
    """The lists and patterns of endings.py and translit.py, for netlify/words.js."""
    return {
        "translit": {"vowels": translit.VOWELS, "signs": translit.SIGNS, "consonants": translit.CONSONANTS,
                     "pulli": translit.PULLI},
        "cases": endings._CASES, "clitics": endings._CLITICS, "joined": endings._JOINED, "fused": endings._FUSED,
        "irregular": endings._IRREGULAR, "min_stem": endings.MIN_STEM, "vowel": endings.VOWEL,
        "strong": endings._STRONG.pattern, "weak": endings._WEAK.pattern,
        "after_past": endings._AFTER_PAST.pattern, "hard": endings._HARD, "after_hard": endings._AFTER_HARD.pattern,
        "whole": [[p.pattern, stem, verb] for p, stem, verb in endings._WHOLE],
        "become": [p.pattern for p in endings._BECOME], "making": endings._MAKING.pattern,
        "helpers": endings._HELPERS.pattern, "grantha": GRANTHA.pattern,
        "first": FIRST.pattern, "sound": SOUND.pattern, "sign": SIGN,
        "finals": _FINALS, "initials": _INITIALS,
    }


def only_dedr(engine: OriginEngine) -> dict[str, list[dict[str, Any]]]:
    """Transliterated words that the Lexicon lacks and DEDR has, with their evidence (OriginEngine._unlisted)."""
    letters = set("".join((*translit.VOWELS.values(), *translit.SIGNS.values(), *translit.CONSONANTS.values())))
    listed = {translit.translit(w) for w in engine.by_stem}
    out = {}
    for roman, hits in engine.dedr_meaning.items():
        found = {n: f for n, f, _ in hits}
        if roman not in listed and set(roman) <= letters and not any(
                engine.dedr.entries[n].get("appendix") for n in found):
            out[roman] = [asdict(engine._cite_dedr(n, f)) for n, f in found.items()]
    return out


def text_index(engine: OriginEngine) -> dict[str, Any]:
    """Every spelling with its label, one per line, so that a whole text is checked with one download."""
    labels = [x.value for x in Label if x not in (Label.UNCLEAR, Label.BY_MEANING)]
    languages: dict[str, int] = {"": 0}
    sources: dict[str, int] = {"": 0}

    def number(n: int) -> str:
        digits = "0123456789abcdefghijklmnopqrstuvwxyz"
        return (number(n // 36) if n >= 36 else "") + digits[n % 36]

    def flag(d: Decision) -> str:
        return {Label.UNCLEAR: "1", Label.CONTESTED: "2"}.get(d.label, "0")

    def usual(word: str) -> str:
        """A letter for the label of the word's usual meaning, which decides alone (D-31)."""
        label = engine.decide(word).label.value if word in engine.usual else ""
        return "abcdefgh"[labels.index(label)] if label in labels else ""

    def group(kind: str, senses: list[Sense], main: int) -> str:
        label = engine._overall("", senses, "", main).label
        d = next((s.decision for s in senses if s.decision.label == label), None)
        language = d.language if d else ""
        source = d.evidence[0].source if d and d.evidence else ""
        mask = sum(1 << labels.index(x) for x in {s.decision.label.value for s in senses} & set(labels))
        return ",".join((kind + flag(senses[main].decision), number(mask),
                         number(languages.setdefault(language, len(languages))),
                         number(sources.setdefault(source, len(sources)))))

    def meanings(found: list[int]) -> tuple[list[Sense], int]:
        main = engine._main(found)
        return [s for i in found for s in engine._meanings(i)], sum(len(engine._meanings(i)) for i in found[:main])

    def part(roman: str) -> str:
        """The one label of a word as part of a compound, "-" if its meanings disagree (OriginEngine._agree)."""
        label = engine._agree(engine._lookup(roman), _Entry("", {}, "", "", False, 0), f"part:{roman}").label.value
        return str(labels.index(label)) if label in labels else "-"

    lines = []
    spelled = {translit.translit(w) for w in engine.by_stem}
    for word, found in sorted(((w, sorted(f)) for w, f in engine.by_stem.items()), key=lambda x: x[1][0]):
        senses, main = meanings(found)
        kinds = {i: engine._kind(engine.entries[i])[0] for i in found}
        groups = [[i for i in found if kinds[i] == "n"], [i for i in found if kinds[i] != "n"]]
        codes = [group("n" if kinds[g[0]] == "n" else "b" if len({kinds[i] for i in g}) > 1 else kinds[g[0]], *meanings(g))
                 for g in sorted((g for g in groups if g), key=min)]
        roman = translit.translit(word)
        lines.append(" ".join([word, (usual(word) or flag(senses[main].decision)) + (
            part(roman) if roman in engine.by_roman else ""), *codes]))
    for (_, verb), word in sorted(engine.wiktionary.settling.items(), key=lambda x: x[1]):
        if word not in engine.by_stem:
            r = engine.decide(word)
            lines.append(f"{word} 0 {group('y' if verb else 'x', list(r.senses), 0)}")
    return {"rules": rules(), "labels": labels, "languages": list(languages), "sources": list(sources),
            "words": "\n".join(lines), "dedr": sorted(only_dedr(engine)),
            # printed in the Lexicon with a transliteration of their own
            "parts": [[roman, part(roman), engine.entries[engine._lookup(roman)[0]].stem]
                      for roman in sorted(set(engine.by_roman) - spelled)]}


def build(engine: OriginEngine, etymology: EtymologicalDictionary, out: Path) -> dict[str, int]:
    page = ROOT / "engine" / "verchol" / "page"
    if out.exists():
        if any(out.iterdir()) and not (out / "snapshot.js").exists():
            raise SystemExit(f"{out} holds something else; choose another folder")
        shutil.rmtree(out)
    shutil.copytree(page, out)
    for name in ("snapshot.js", "words.js"):
        shutil.copy(ROOT / "netlify" / name, out)
    index = (out / "index.html").read_text(encoding="utf-8")
    tag = '<script type="module" src="app.js"></script>'
    assert tag in index
    (out / "index.html").write_text(
        index.replace(tag, f'<script type="module" src="snapshot.js"></script>\n  {tag}'), encoding="utf-8")

    data = out / "data"
    write(data / "index.json", FILES)
    ids = set()
    for name, items in (("queue", engine.queue()), ("grantha", engine.grantha())):
        rows = []
        for key, words, _ in items:
            form, gloss = engine.name(key)
            rows.append({"id": key, "form": form, "gloss": gloss, "words": words})
            ids.add(key)
        write(data / f"{name}.json", rows)
    write(data / "text.json", text_index(engine))
    checks = engine.checks()
    write(data / "checks.json", [{"id": s.id, "form": s.headword, "gloss": s.gloss} for s in checks])
    # an unclear word can also be opened from the root it waits for
    ids |= {s.id for s in checks} | {s.id for s in engine.all() if s.decision.waits_for}

    def question(key: str) -> dict[str, Any]:
        q = engine.question(key)
        word = bare_stem(q.form)
        known = etymology.known(word)
        return {"id": key, "form": q.form, "word": word, "words": q.words, "hint": q.hint,
                "waiting": [short(s) for s in q.waiting], "lexicon": [sense(s) for s in q.lexicon],
                "dedr": [asdict(e) for e in q.dedr], "wiktionary": [asdict(e) for e in q.wiktionary],
                "etymology": None if known is None else [asdict(e) for e in known]}

    def word(form: str) -> dict[str, Any]:
        r = engine.decide(form)
        verb = {s.id: s.id in engine.by_id and engine.entries[engine.by_id[s.id]].verb for s in r.senses}
        return {"word": form, "label": r.label, "senses": [{**sense(s), "verb": verb[s.id]} for s in r.senses], "note": r.note}

    write_shards(data / "etymology", FILES["etymology"], ((w, [asdict(e) for e in x]) for w, x in etymology.all()))
    return {"questions": write_shards(data / "questions", FILES["questions"], ((k, question(k)) for k in sorted(ids))),
            "words": write_shards(data / "words", FILES["words"], (
                *((w, word(w)) for w in engine.words()), *only_dedr(engine).items()))}


def main() -> None:
    data = ROOT / "data"
    engine = OriginEngine.load(data / "dedr", data / "mtl", None,
                               ReviewLog(data / "reviews" / "origin.jsonl").read(), data / "wiktionary",
                               data / "sorkuvai" / "sorkuvai.jsonl", data / "usual" / "usual.jsonl")
    print(build(engine, EtymologicalDictionary(data / "sorkuvai" / "sorkuvai.jsonl"), Path(sys.argv[1])))


if __name__ == "__main__":
    main()
