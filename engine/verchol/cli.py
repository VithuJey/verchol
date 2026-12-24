"""Command line: verchol serve | origin | queue | review | evaluate | ingest | export-cypher"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .classify import evaluate
from .config import BRIEF_LITERAL_CONFIG, DEFAULT_CONFIG
from .cypher import export_cypher
from .dedr import DedrLexicon
from .ingest import load_jsonl
from .mtl import MtlLexicon
from .origin import Label, OriginEngine
from .reviews import ReviewLog
from .store import GraphStore

DATA = Path(__file__).resolve().parents[2] / "data"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="verchol")
    p.add_argument("--literal", action="store_true", help="apply TB-01 literally (neutral mode off)")
    p.add_argument("--dedr", help="directory of DEDR JSONL records to look up Tier A cognates in")
    p.add_argument("--mtl", help="directory of Madras Tamil Lexicon JSONL records; adds what it says, scores unchanged")
    sub = p.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("evaluate", help="score a JSONL file and print a table")
    e.add_argument("path")
    i = sub.add_parser("ingest", help="load a JSONL file into a SQLite graph")
    i.add_argument("path")
    i.add_argument("--db", default="verchol.db")
    x = sub.add_parser("export-cypher", help="print the graph as Cypher MERGE statements")
    x.add_argument("--db", default="verchol.db")
    o = sub.add_parser("origin", help="Tamil, foreign or hybrid, and which source says so")
    o.add_argument("words", nargs="+")
    q = sub.add_parser("queue", help="what unclear words wait for, most used first")
    q.add_argument("--top", type=int, default=30)
    r = sub.add_parser("review", help="record a decision on an item of the queue")
    r.add_argument("id")
    r.add_argument("label", help="tamil, other_dravidian, foreign, hybrid; unclear withdraws a decision")
    r.add_argument("--reason", required=True)
    r.add_argument("--reviewer", required=True)
    r.add_argument("--language", default="")
    for s in (o, q, r):
        s.add_argument("--data", type=Path, default=DATA, help="directory holding dedr/, mtl/, wiktionary/, thamizhi-morph/")
        s.add_argument("--reviews", type=Path, help="default: <data>/reviews/origin.jsonl")
    o.add_argument("--no-morph", action="store_true", help="do not use ThamizhiMorph even if foma is installed")
    w = sub.add_parser("serve", help="start the engine and the review page")
    w.add_argument("--port", type=int, default=8000)
    a = p.parse_args(argv)
    if a.cmd == "serve":
        import uvicorn
        print(f"Review page: http://127.0.0.1:{a.port}")
        uvicorn.run("verchol.api:app", host="127.0.0.1", port=a.port, log_level="warning")
        return 0
    if a.cmd in ("origin", "queue", "review"):
        return _origin(a)
    cfg = BRIEF_LITERAL_CONFIG if a.literal else DEFAULT_CONFIG

    dedr = DedrLexicon.load(a.dedr) if a.dedr else None
    mtl = MtlLexicon.load(a.mtl) if a.mtl else None

    if a.cmd == "evaluate":
        print(f"{'id':<7}{'form':<14}{'rank':>4}{'score':>7}  {'g5':<30}{'tag':<38}queue")
        for ev in load_jsonl(a.path):
            ev, flags = dedr.apply(ev) if dedr else (ev, {})
            notes = mtl.flags(ev) if mtl else {}
            for r in evaluate(ev, cfg):
                print(f"{ev.id:<7}{ev.form:<14}{r.hypothesis_rank:>4}{r.score!s:>7}  "
                      f"{r.gates.g5.value:<30}{r.tag.value:<38}{r.queue.value if r.queue else '-'}"
                      + (f"  [{flags[r.hypothesis_rank]}]" if flags else ""))
                for note in notes.get(r.hypothesis_rank, ()):
                    print(f"{'':<7}{note}")
    elif a.cmd == "ingest":
        import json
        store = GraphStore(a.db, cfg, dedr, mtl)
        with open(a.path, encoding="utf-8") as f:
            n = 0
            for line in f:
                if line.strip():
                    store.ingest(json.loads(line))
                    n += 1
        print(f"Ingested {n} lexemes into {a.db}")
    elif a.cmd == "export-cypher":
        sys.stdout.write(export_cypher(GraphStore(a.db, cfg)))
    return 0


def _origin(a: argparse.Namespace) -> int:
    log = ReviewLog(a.reviews or a.data / "reviews" / "origin.jsonl")
    morph = a.data / "thamizhi-morph" if a.cmd == "origin" and not a.no_morph else None
    engine = OriginEngine.load(a.dedr or a.data / "dedr", a.mtl or a.data / "mtl", morph, log.read(), a.data / "wiktionary",
                               a.data / "sorkuvai" / "sorkuvai.jsonl", a.data / "usual" / "usual.jsonl")
    if a.cmd == "review":
        if not engine.known(a.id):
            print(f"no such item: {a.id}", file=sys.stderr)
            return 1
        try:
            print(log.add(a.id, a.label, a.reason, a.reviewer, a.language))
        except ValueError as e:
            print(e, file=sys.stderr)
            return 1
    elif a.cmd == "queue":
        for key, n, examples in engine.queue()[: a.top]:
            print(f"{n:>5}  {key:<34} {', '.join(examples)}")
    else:
        for word in a.words:
            result = engine.decide(word)
            print(f"{word}: {result.label.value}" + (f"  ({result.note})" if result.note else ""))
            for s in result.senses:
                d = s.decision
                language = f" [{d.language}]" if d.language else ""
                print(f"  {s.headword} \"{s.gloss}\": {d.label.value}{language}")
                if d.parts:
                    print("    parts: " + " + ".join(f"{x.form} ({x.label.value})" for x in d.parts))
                for x in d.evidence:
                    print(f"    {x.source} {x.entry}: {x.says}" + (f"  {x.url}" if x.url else ""))
                for x in s.also:
                    print(f"    {'Tamil' if d.label == Label.CONTESTED else 'also'}: {x.source} {x.entry}: {x.says}")
                if d.waits_for:
                    print("    waits for: " + ", ".join(sorted(d.waits_for)))
                if d.check:
                    print(f"    check: {d.check}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
