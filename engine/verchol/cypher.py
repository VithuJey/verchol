"""Export the SQLite graph as Cypher MERGE statements (Neo4j / Memgraph)."""

from __future__ import annotations

import json
from typing import Any

from .store import GraphStore


def _lit(v: Any) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, (dict, list)):
        v = json.dumps(v, ensure_ascii=False, sort_keys=True)  # nested values stored as JSON strings
    return "'" + str(v).replace("\\", "\\\\").replace("'", "\\'") + "'"


def _props(d: dict[str, Any]) -> str:
    return "{" + ", ".join(f"`{k}`: {_lit(v)}" for k, v in sorted(d.items())) + "}"


def export_cypher(store: GraphStore) -> str:
    out: list[str] = []
    rows = store.db.execute("SELECT id FROM nodes ORDER BY label, key").fetchall()
    for r in rows:
        n = store.node(r["id"]) or {}
        label, key = n.pop("label"), n.pop("key")
        n.pop("id")
        out.append(f"MERGE (n:{label} {{key: {_lit(key)}}}) SET n += {_props(n)};")
    for e in store.edges():
        src, dst = store.node(e["src"]) or {}, store.node(e["dst"]) or {}
        props = {k: v for k, v in e.items() if k not in ("id", "type", "src", "dst")}
        out.append(
            f"MATCH (a:{src['label']} {{key: {_lit(src['key'])}}}), (b:{dst['label']} {{key: {_lit(dst['key'])}}}) "
            f"MERGE (a)-[:{e['type']} {_props(props)}]->(b);"
        )
    return "\n".join(out) + "\n"
