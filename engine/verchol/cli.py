"""Command line: verchol evaluate | ingest | export-cypher"""

from __future__ import annotations

import argparse
import sys

from .classify import evaluate
from .config import BRIEF_LITERAL_CONFIG, DEFAULT_CONFIG
from .cypher import export_cypher
from .dedr import DedrLexicon
from .ingest import load_jsonl
from .mtl import MtlLexicon
from .store import GraphStore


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
    a = p.parse_args(argv)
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


if __name__ == "__main__":
    raise SystemExit(main())
