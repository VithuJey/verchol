"""Lexicographer review API (FastAPI). Run: uvicorn verchol.api:app --reload"""

from __future__ import annotations

import os
import threading
from collections.abc import Iterator
from dataclasses import asdict
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .dedr import DedrLexicon
from .models import Queue
from .mtl import MtlLexicon
from .origin import Label, OriginEngine, bare_stem
from .reviews import ReviewLog
from .sorkuvai import EtymologicalDictionary, Unavailable
from .store import QUEUE_A_STEPS, ReviewError, GraphStore

app = FastAPI(title="Verchol review API", version="0.1.0")
_store: GraphStore | None = None


def get_store() -> GraphStore:
    global _store
    if _store is None:
        dedr, mtl = os.environ.get("VERCHOL_DEDR"), os.environ.get("VERCHOL_MTL")
        _store = GraphStore(os.environ.get("VERCHOL_DB", "verchol.db"),
                            dedr=DedrLexicon.load(dedr) if dedr else None,
                            mtl=MtlLexicon.load(mtl) if mtl else None)
    return _store


def set_store(store: GraphStore) -> None:
    """Swap the store (tests, notebooks)."""
    global _store
    _store = store


DATA = Path(__file__).resolve().parents[2] / "data"
_origin: tuple[OriginEngine, ReviewLog] | None = None
_origin_lock = threading.Lock()


def get_origin() -> Iterator[tuple[OriginEngine, ReviewLog]]:
    """Loaded on first use, one request at a time."""
    global _origin
    with _origin_lock:
        if _origin is None:
            env = os.environ
            log = ReviewLog(env.get("VERCHOL_REVIEWS") or DATA / "reviews" / "origin.jsonl")
            _origin = (OriginEngine.load(
                env.get("VERCHOL_DEDR") or DATA / "dedr", env.get("VERCHOL_MTL") or DATA / "mtl",
                env.get("VERCHOL_MORPH", DATA / "thamizhi-morph") or None, log.read(),
                env.get("VERCHOL_WIKTIONARY") or DATA / "wiktionary",
                env.get("VERCHOL_SORKUVAI") or DATA / "sorkuvai" / "sorkuvai.jsonl", DATA / "usual" / "usual.jsonl"), log)
        yield _origin


_etymology: EtymologicalDictionary | None = None
_etymology_lock = threading.Lock()  # apart from the engine's: the site can be slow


def get_etymology() -> EtymologicalDictionary:
    global _etymology
    if _etymology is None:
        _etymology = EtymologicalDictionary(
            os.environ.get("VERCHOL_SORKUVAI") or DATA / "sorkuvai" / "sorkuvai.jsonl")
    return _etymology


class OriginReviewIn(BaseModel):
    id: str
    label: str
    reason: str
    reviewer: str
    language: str = ""


class StepIn(BaseModel):
    reviewer: str
    note: str = ""
    data: dict[str, Any] = Field(default_factory=dict)


class ResolveIn(BaseModel):
    reviewer: str
    tag: str
    lock_contested: bool = False
    note: str = ""


class OverrideIn(BaseModel):
    gate: str
    value: str
    reason: str
    reviewer: str
    source: str = ""


class ReopenIn(BaseModel):
    reason: str
    queue: Queue | None = None


def _err(e: Exception) -> HTTPException:
    if isinstance(e, KeyError):
        return HTTPException(404, f"Not found: {e}")
    return HTTPException(422, str(e))


def _eval_out(evals) -> list[dict[str, Any]]:
    return [
        {"hypothesis_rank": e.hypothesis_rank, "score": str(e.score), "tag": e.tag.value,
         "queue": e.queue.value if e.queue else None, "g5": e.gates.g5.value,
         "reasons": list(e.reasons)}
        for e in evals
    ]


@app.get("/checklist")
def checklist() -> list[str]:
    return list(QUEUE_A_STEPS)


@app.post("/lexemes")
def ingest(raw: dict[str, Any], store: GraphStore = Depends(get_store)):
    try:
        return _eval_out(store.ingest(raw))
    except (KeyError, ValueError) as e:
        raise _err(e)


@app.get("/lexemes/{lexeme_id}")
def lexeme(lexeme_id: str, store: GraphStore = Depends(get_store)):
    n = store.node(f"Lexeme:{lexeme_id}")
    if not n:
        raise HTTPException(404, "Not found")
    lid = n["id"]
    return {
        **{k: v for k, v in n.items() if k != "evidence"},
        "hypotheses": [
            {"rank": e["hypothesis_rank"], "root": (store.node(e["dst"]) or {}).get("form"),
             "derivation_path": e["derivation_path"]}
            for e in store.edges("DERIVED_FROM", src=lid)
        ],
        "evaluations": [store.node(e["dst"]) for e in store.edges("EVALUATED_BY", src=lid)
                        if (store.node(e["dst"]) or {}).get("current")],
        "overrides": store.overrides(lexeme_id),
    }


@app.post("/lexemes/{lexeme_id}/overrides")
def override(lexeme_id: str, body: OverrideIn, store: GraphStore = Depends(get_store)):
    try:
        return _eval_out(store.add_override(lexeme_id, body.gate, body.value, body.reason,
                                            body.reviewer, body.source))
    except (KeyError, ValueError) as e:
        raise _err(e)


@app.post("/lexemes/{lexeme_id}/reopen")
def reopen(lexeme_id: str, body: ReopenIn, store: GraphStore = Depends(get_store)):
    try:
        return store.reopen(lexeme_id, body.reason, body.queue.value if body.queue else None)
    except (KeyError, ReviewError) as e:
        raise _err(e)


@app.get("/queues/{queue}")
def queue(queue: Queue, store: GraphStore = Depends(get_store)):
    return store.queue(queue.value)


@app.get("/tasks/{task_id}")
def task(task_id: str, store: GraphStore = Depends(get_store)):
    try:
        return store.task(task_id)
    except KeyError as e:
        raise _err(e)


@app.post("/tasks/{task_id}/steps/{step}")
def step(task_id: str, step: str, body: StepIn, store: GraphStore = Depends(get_store)):
    try:
        return store.complete_step(task_id, step, body.reviewer, body.note, body.data)
    except (KeyError, ReviewError) as e:
        raise _err(e)


@app.post("/tasks/{task_id}/resolve")
def resolve(task_id: str, body: ResolveIn, store: GraphStore = Depends(get_store)):
    try:
        return store.resolve(task_id, body.reviewer, body.tag, body.lock_contested, body.note)
    except (KeyError, ValueError) as e:
        raise _err(e)


# --- Tamil, foreign or hybrid (D-17) ---


def _plain(x: Any) -> Any:
    """Dataclass to JSON; sets become sorted lists so output is stable."""
    if isinstance(x, dict):
        return {k: _plain(v) for k, v in x.items()}
    if isinstance(x, frozenset):
        return sorted(x)
    return [_plain(v) for v in x] if isinstance(x, (list, tuple)) else x


@app.get("/origin/queue")
def origin_queue(limit: int = 50, offset: int = 0, origin=Depends(get_origin)):
    return _items(origin[0], origin[0].queue(), limit, offset)


@app.get("/origin/grantha")
def origin_grantha(limit: int = 50, offset: int = 0, origin=Depends(get_origin)):
    """The part of the queue with a Grantha letter that the sources call Tamil (D-22)."""
    return _items(origin[0], origin[0].grantha(), limit, offset)


def _items(engine: OriginEngine, items: list, limit: int, offset: int) -> dict[str, Any]:
    out = []
    for key, words, examples in items[max(offset, 0) :][: max(limit, 0)]:
        form, gloss = engine.name(key)
        out.append({"id": key, "form": form, "gloss": gloss, "words": words, "examples": list(examples)})
    return {"total": len(items), "unsettled": engine.unsettled(), "items": out}


@app.get("/origin/question")
def origin_question(id: str, origin=Depends(get_origin), etymology=Depends(get_etymology)):
    try:
        q = origin[0].question(id)
        word = bare_stem(q.form)
        known = etymology.known(word)
        return {**_plain(asdict(q)), "word": word,
                "etymology": None if known is None else [asdict(e) for e in known]}
    except KeyError as e:
        raise _err(e)


class EtymologyIn(BaseModel):
    word: str = Field(pattern=r"^[\u0b82-\u0bd7]{1,60}$")


@app.post("/origin/etymology")
def origin_etymology(body: EtymologyIn, etymology=Depends(get_etymology)):
    """Ask the Etymological Dictionary's site, once for each word (D-19)."""
    with _etymology_lock:
        try:
            entries = etymology.look_up(body.word)
            if _origin:  # the answer can make a loan contested (D-29)
                _origin[0].learn(body.word, entries)
            return [asdict(e) for e in entries]
        except Unavailable as e:
            raise HTTPException(503, str(e))


@app.get("/origin/checks")
def origin_checks(limit: int = 50, offset: int = 0, origin=Depends(get_origin)):
    """Settled entries where DEDR has the spelling with another meaning."""
    items = origin[0].checks()
    return {"total": len(items), "items": [
        {"id": s.id, "form": s.headword, "gloss": s.gloss} for s in items[max(offset, 0) :][: max(limit, 0)]]}


@app.post("/origin/reviews")
def origin_review(body: OriginReviewIn, origin=Depends(get_origin)):
    engine, log = origin
    if not engine.known(body.id):
        raise HTTPException(404, f"Not found: {body.id}")
    try:
        record = log.add(body.id, body.label, body.reason, body.reviewer, body.language)
    except ValueError as e:
        raise _err(e)
    engine.review(record)
    return {**record, "unsettled": engine.unsettled()}


class WordsIn(BaseModel):
    words: list[str] = Field(max_length=5000)


@app.post("/origin/words")
def origin_words(body: WordsIn, origin=Depends(get_origin)):
    """Labels for the words of a page, short enough for a tooltip."""
    words = [w for w in dict.fromkeys(body.words) if w and len(w) <= 100 and len(w.split()) == 1]
    out = {}
    for r in origin[0].decide_all(words):
        first = next((s for s in r.senses if s.decision.label == r.label), r.senses[0])
        out[r.word] = {
            "label": r.label.value, "headword": first.headword, "gloss": first.gloss, "note": r.note,
            "language": first.decision.language, "parts": _plain([asdict(p) for p in first.decision.parts]),
            "evidence": _plain([asdict(e) for e in first.decision.evidence]),
            "tamil": _plain([asdict(e) for e in first.also]) if r.label == Label.CONTESTED else [],
            "meanings": [{"headword": s.headword, "gloss": s.gloss, "label": s.decision.label.value,
                          "language": s.decision.language, "source": s.decision.evidence[0].source if s.decision.evidence else ""}
                         for s in r.senses] if r.label == Label.BY_MEANING else []}
    return out


@app.get("/origin/words/{word}")
def origin_word(word: str, origin=Depends(get_origin)):
    if not word.strip() or len(word.split()) != 1:
        raise HTTPException(422, "One word at a time")
    return _plain(asdict(origin[0].decide(word.strip())))


# The review page. Last, so that every address above comes first.
app.mount("/", StaticFiles(directory=Path(__file__).parent / "page", html=True))
