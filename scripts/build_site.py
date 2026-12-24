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

from verchol.origin import Decision, OriginEngine, Sense, bare_stem  # noqa: E402
from verchol.reviews import ReviewLog  # noqa: E402
from verchol.sorkuvai import EtymologicalDictionary  # noqa: E402

FILES = {"words": 1024, "questions": 512}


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
    return {"id": s.id, "headword": s.headword, "gloss": s.gloss, "decision": decision(s.decision)}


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


def build(engine: OriginEngine, etymology: EtymologicalDictionary, out: Path) -> dict[str, int]:
    page = ROOT / "engine" / "verchol" / "page"
    if out.exists():
        if any(out.iterdir()) and not (out / "snapshot.js").exists():
            raise SystemExit(f"{out} holds something else; choose another folder")
        shutil.rmtree(out)
    shutil.copytree(page, out)
    shutil.copy(ROOT / "netlify" / "snapshot.js", out)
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
    checks = engine.checks()
    write(data / "checks.json", [{"id": s.id, "form": s.headword, "gloss": s.gloss} for s in checks])
    # an unclear word can also be opened from the root it waits for
    ids |= {s.id for s in checks} | {s.id for s in engine.all() if s.decision.waits_for}

    def question(key: str) -> dict[str, Any]:
        q = engine.question(key)
        word = bare_stem(q.form)
        known = etymology.known(word)
        return {"id": key, "form": q.form, "word": word, "words": q.words,
                "waiting": [short(s) for s in q.waiting], "lexicon": [sense(s) for s in q.lexicon],
                "dedr": [asdict(e) for e in q.dedr], "wiktionary": [asdict(e) for e in q.wiktionary],
                "etymology": None if known is None else [asdict(e) for e in known]}

    def word(form: str) -> dict[str, Any]:
        r = engine.decide(form)
        return {"word": form, "label": r.label, "senses": [sense(s) for s in r.senses], "note": r.note}

    return {"questions": write_shards(data / "questions", FILES["questions"], ((k, question(k)) for k in sorted(ids))),
            "words": write_shards(data / "words", FILES["words"], ((w, word(w)) for w in engine.words()))}


def main() -> None:
    data = ROOT / "data"
    engine = OriginEngine.load(data / "dedr", data / "mtl", None,
                               ReviewLog(data / "reviews" / "origin.jsonl").read(), data / "wiktionary")
    print(build(engine, EtymologicalDictionary(data / "sorkuvai" / "sorkuvai.jsonl"), Path(sys.argv[1])))


if __name__ == "__main__":
    main()
