"""Property-graph store on SQLite (nodes + edges tables), Cypher-exportable.

Node labels: Lexeme, Root, Morpheme, Sense, GateEvaluation, ExternalForm, ReviewTask
Edge types:  DERIVED_FROM, HAS_MORPHEME, COGNATE_ROOT_IN, HAS_SENSE, EVALUATED_BY,
             CONVERGES_WITH, QUEUED_FOR_REVIEW, RESOLVED_BY
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import asdict, replace
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from .classify import evaluate_hypothesis
from .config import DEFAULT_CONFIG, EngineConfig
from .dedr import DedrLexicon
from .ingest import lexeme_from_dict
from .models import Evaluation, G5Class, IARelation, LexemeEvidence, Tag
from .mtl import MtlLexicon

SCHEMA = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")

# Queue A checklist (brief section 6.4), in the order a reviewer must complete it.
QUEUE_A_STEPS = (
    "inspect_root_cluster",
    "verify_cross_branch_root",
    "separate_senses",
    "audit_external_ia_link",
    "set_tag_or_lock",
)

# Reviewers may only set the discrete values the rules themselves produce (DECISIONS.md D-04).
ALLOWED_OVERRIDES: dict[str, set[Decimal]] = {
    "s1": {Decimal(x) for x in ("0", "0.5", "1")},
    "t_a": {Decimal(x) for x in ("0", "0.5", "1")},
    "t_b": {Decimal(x) for x in ("0", "1")},
    "s3": {Decimal(x) for x in ("0", "0.5", "1")},
    "s4": {Decimal(x) for x in ("0", "0.5", "0.75", "1")},
}


class ReviewError(ValueError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _json(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False, default=str, sort_keys=True)


class GraphStore:
    def __init__(self, path: str | Path = ":memory:", cfg: EngineConfig = DEFAULT_CONFIG,
                 dedr: DedrLexicon | None = None, mtl: MtlLexicon | None = None):
        self.dedr = dedr
        self.mtl = mtl
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.cfg = cfg

    # ---------- low-level graph ops ----------

    def upsert_node(self, label: str, key: str, props: dict[str, Any]) -> str:
        row = self.db.execute(
            "SELECT id, props FROM nodes WHERE label=? AND key=?", (label, key)
        ).fetchone()
        if row:
            merged = {**json.loads(row["props"]), **props}
            self.db.execute("UPDATE nodes SET props=? WHERE id=?", (_json(merged), row["id"]))
            return row["id"]
        nid = f"{label}:{key}"
        self.db.execute(
            "INSERT INTO nodes(id, label, key, props) VALUES (?,?,?,?)",
            (nid, label, key, _json(props)),
        )
        return nid

    def add_edge(self, etype: str, src: str, dst: str, props: dict[str, Any] | None = None) -> str:
        p = props or {}
        row = self.db.execute(
            "SELECT id FROM edges WHERE type=? AND src=? AND dst=? AND props=?",
            (etype, src, dst, _json(p)),
        ).fetchone()
        if row:
            return row["id"]
        eid = uuid.uuid4().hex[:12]
        self.db.execute(
            "INSERT INTO edges(id, type, src, dst, props) VALUES (?,?,?,?,?)",
            (eid, etype, src, dst, _json(p)),
        )
        return eid

    def node(self, nid: str) -> dict[str, Any] | None:
        row = self.db.execute("SELECT * FROM nodes WHERE id=?", (nid,)).fetchone()
        if not row:
            return None
        return {"id": row["id"], "label": row["label"], "key": row["key"], **json.loads(row["props"])}

    def nodes(self, label: str) -> list[dict[str, Any]]:
        rows = self.db.execute("SELECT id FROM nodes WHERE label=? ORDER BY id", (label,)).fetchall()
        return [self.node(r["id"]) for r in rows]  # type: ignore[misc]

    def edges(self, etype: str | None = None, src: str | None = None, dst: str | None = None):
        q, args = "SELECT * FROM edges WHERE 1=1", []
        for col, val in (("type", etype), ("src", src), ("dst", dst)):
            if val is not None:
                q += f" AND {col}=?"
                args.append(val)
        return [
            {"id": r["id"], "type": r["type"], "src": r["src"], "dst": r["dst"], **json.loads(r["props"])}
            for r in self.db.execute(q + " ORDER BY rowid", args).fetchall()
        ]

    # ---------- ingestion ----------

    def ingest(self, raw: dict[str, Any]) -> list[Evaluation]:
        """Write a lexeme, its hypotheses and senses, evaluate it and queue it if needed."""
        ev, _ = self._evidence(raw)
        with self.db:
            lex = self.upsert_node(
                "Lexeme",
                ev.id,
                {"form": ev.form, "translit": ev.translit, "evidence": raw, "locked": None},
            )
            for infl in ev.inflections:
                m = self.upsert_node("Morpheme", infl, {"form": infl, "kind": "inflectional"})
                self.add_edge("HAS_MORPHEME", lex, m, {"role": "inflectional"})

            for h in sorted(ev.hypotheses, key=lambda h: h.rank):
                root = self.upsert_node(
                    "Root", h.root, {"form": h.root, "allomorphs": list(h.allomorphs)}
                )
                self.add_edge(
                    "DERIVED_FROM",
                    lex,
                    root,
                    {"hypothesis_rank": h.rank, "derivation_path": h.derivation_path},
                )
                for sfx in h.suffixes:
                    m = self.upsert_node("Morpheme", sfx, {"form": sfx, "kind": "derivational"})
                    self.add_edge("HAS_MORPHEME", lex, m, {"role": "derivational", "hypothesis_rank": h.rank})
                for c in h.cognates:
                    xf = self.upsert_node(
                        "ExternalForm",
                        f"{c.language}:{c.form or h.root}",
                        {"language": c.language, "branch": c.branch, "form": c.form, "kind": "cognate"},
                    )
                    self.add_edge("COGNATE_ROOT_IN", root, xf, {"branch": c.branch})

            # EC-G5-04: one Sense node per sense, never merged across languages.
            ia_nodes: dict[str, str] = {}
            for ia in ev.ia_forms:
                ia_nodes[ia.language] = self.upsert_node(
                    "ExternalForm",
                    f"{ia.language}:{ia.form}",
                    {"language": ia.language, "form": ia.form, "gloss": ia.gloss,
                     "pie_root": ia.pie_root.value, "kind": "indo_aryan"},
                )
            for i, s in enumerate(ev.senses):
                sn = self.upsert_node(
                    "Sense",
                    f"{ev.id}:{s.language_scope}:{i}",
                    {"gloss": s.gloss, "grounding": s.grounding.value,
                     "language_scope": s.language_scope, "dialect": s.dialect},
                )
                owner = lex if s.language_scope == "Tamil" else ia_nodes.get(s.language_scope, lex)
                self.add_edge("HAS_SENSE", owner, sn)

            evals = self._evaluate_and_route(ev, lex)
            self._link_external(ev, lex, evals[0])
        return evals

    def _evidence(self, raw: dict[str, Any]) -> tuple[LexemeEvidence, dict[int, str]]:
        """Stored evidence stays as supplied; DEDR cognates are looked up on each read."""
        ev = lexeme_from_dict(raw)
        return self.dedr.apply(ev) if self.dedr else (ev, {})

    def _link_external(self, ev: LexemeEvidence, lex: str, top: Evaluation) -> None:
        for ia in ev.ia_forms:
            xf = f"ExternalForm:{ia.language}:{ia.form}"
            if ev.re_borrowed:
                # EC-G5-05: keep the native DERIVED_FROM edges AND record the loop.
                self.add_edge("CONVERGES_WITH", lex, xf,
                              {"relation_kind": "RE_BORROWED", "direction": "DRAVIDIAN->INDO_ARYAN->TAMIL"})
            elif ia.relation == IARelation.SOURCE:
                self.add_edge("CONVERGES_WITH", lex, xf,
                              {"relation_kind": "LOAN_SOURCE", "direction": "INDO_ARYAN->TAMIL"})
            else:
                kind = ("SUBSTRATE" if top.gates.g5 == G5Class.SUBSTRATE_REVERSE_BORROWING
                        else "COLLISION")
                self.add_edge("CONVERGES_WITH", lex, xf, {"relation_kind": kind, "direction": "UNDETERMINED"})

    # ---------- evaluation + routing ----------

    def overrides(self, lexeme_id: str) -> list[dict[str, Any]]:
        rows = self.db.execute(
            "SELECT * FROM overrides WHERE lexeme_id=? ORDER BY rowid", (lexeme_id,)
        ).fetchall()
        return [dict(r) for r in rows]

    def _active_overrides(self, lexeme_id: str) -> tuple[dict[str, Decimal], G5Class | None]:
        vals: dict[str, Decimal] = {}
        g5: G5Class | None = None
        for o in self.overrides(lexeme_id):  # later rows win
            if o["gate"] == "g5":
                g5 = G5Class(o["value"])
            else:
                vals[o["gate"]] = Decimal(o["value"])
        return vals, g5

    def _evaluate_and_route(self, ev: LexemeEvidence, lex: str) -> list[Evaluation]:
        vals, g5 = self._active_overrides(ev.id)
        evals = [
            evaluate_hypothesis(ev, h, self.cfg,
                                vals if h.rank == min(x.rank for x in ev.hypotheses) else None,
                                g5 if h.rank == min(x.rank for x in ev.hypotheses) else None)
            for h in sorted(ev.hypotheses, key=lambda h: h.rank)
        ]
        flags = self._evidence(self.node(lex)["evidence"])[1]
        evals = [
            replace(e, reasons=e.reasons + (flags[e.hypothesis_rank],)) if e.hypothesis_rank in flags else e
            for e in evals
        ]
        if self.mtl:
            notes = self.mtl.flags(ev)
            evals = [replace(e, reasons=e.reasons + notes[e.hypothesis_rank]) for e in evals]
        # Retire previous evaluations.
        for e in self.edges("EVALUATED_BY", src=lex):
            ge = self.node(e["dst"])
            if ge and ge.get("current"):
                self.upsert_node("GateEvaluation", ge["key"], {"current": False})
        stamp = _now()
        for e in evals:
            g = asdict(e.gates)
            g["g5"] = e.gates.g5.value
            ge = self.upsert_node(
                "GateEvaluation",
                f"{ev.id}:r{e.hypothesis_rank}:{uuid.uuid4().hex[:6]}",
                {"hypothesis_rank": e.hypothesis_rank, "gates": g, "score": str(e.score),
                 "tag": e.tag.value, "queue": e.queue.value if e.queue else None,
                 "reasons": list(e.reasons), "current": True, "evaluated_at": stamp,
                 "neutral_mode": self.cfg.neutral_mode},
            )
            self.add_edge("EVALUATED_BY", lex, ge, {"hypothesis_rank": e.hypothesis_rank})

        top = evals[0]
        lexn = self.node(lex) or {}
        if lexn.get("locked") == "CONTESTED":
            tag = Tag.CONTESTED_ORIGIN.value  # a reviewer lock beats the engine
        else:
            tag = top.tag.value
        self.upsert_node("Lexeme", ev.id, {"tag": tag, "score": str(top.score)})
        if top.queue and not self._open_task(lex):
            t = self.upsert_node(
                "ReviewTask",
                f"{ev.id}:{uuid.uuid4().hex[:6]}",
                {"queue": top.queue.value, "status": "open", "lexeme_id": ev.id,
                 "steps": {}, "created_at": stamp},
            )
            self.add_edge("QUEUED_FOR_REVIEW", lex, t, {"queue": top.queue.value})
        return evals

    def re_evaluate(self, lexeme_id: str) -> list[Evaluation]:
        lex = f"Lexeme:{lexeme_id}"
        n = self.node(lex)
        if not n:
            raise KeyError(lexeme_id)
        with self.db:
            return self._evaluate_and_route(self._evidence(n["evidence"])[0], lex)

    def add_override(self, lexeme_id: str, gate: str, value: str, reason: str,
                     reviewer: str, source: str = "") -> list[Evaluation]:
        if not reason.strip():
            raise ReviewError("An override needs a reason")
        if gate == "g5":
            G5Class(value)
        elif gate in ALLOWED_OVERRIDES:
            if Decimal(value) not in ALLOWED_OVERRIDES[gate]:
                allowed = sorted(str(v) for v in ALLOWED_OVERRIDES[gate])
                raise ReviewError(f"{gate} must be one of {allowed}")
        else:
            raise ReviewError(f"Unknown gate {gate!r}")
        with self.db:
            self.db.execute(
                "INSERT INTO overrides(lexeme_id, gate, value, reason, reviewer, source, created_at)"
                " VALUES (?,?,?,?,?,?,?)",
                (lexeme_id, gate, value, reason, reviewer, source, _now()),
            )
        return self.re_evaluate(lexeme_id)

    # ---------- review workflow ----------

    def _open_task(self, lex: str) -> dict[str, Any] | None:
        for e in self.edges("QUEUED_FOR_REVIEW", src=lex):
            t = self.node(e["dst"])
            if t and t["status"] == "open":
                return t
        return None

    def queue(self, queue: str) -> list[dict[str, Any]]:
        return [t for t in self.nodes("ReviewTask") if t["queue"] == queue and t["status"] == "open"]

    def task(self, task_id: str) -> dict[str, Any]:
        t = self.node(task_id)
        if not t or t["label"] != "ReviewTask":
            raise KeyError(task_id)
        return t

    def complete_step(self, task_id: str, step: str, reviewer: str, note: str = "",
                      data: dict[str, Any] | None = None) -> dict[str, Any]:
        t = self.task(task_id)
        if t["status"] != "open":
            raise ReviewError("Task is closed")
        if step not in QUEUE_A_STEPS or step == "set_tag_or_lock":
            raise ReviewError(f"Unknown step {step!r}; finish with resolve()")
        done = t["steps"]
        expected = next(s for s in QUEUE_A_STEPS if s not in done)
        if step != expected:
            raise ReviewError(f"Next step is {expected!r}")
        done[step] = {"reviewer": reviewer, "note": note, "data": data or {}, "at": _now()}
        with self.db:
            self.upsert_node("ReviewTask", t["key"], {"steps": done})
        return self.task(task_id)

    def reopen(self, lexeme_id: str, reason: str, queue: str | None = None) -> dict[str, Any]:
        """Open a new review task (e.g. a second reviewer's audit of an auto-tagged word)."""
        lex = f"Lexeme:{lexeme_id}"
        if not self.node(lex):
            raise KeyError(lexeme_id)
        if self._open_task(lex):
            raise ReviewError("This lexeme already has an open task")
        q = queue or "QUEUE_A_CONVERGENCE_AND_SUBSTRATE"
        with self.db:
            t = self.upsert_node(
                "ReviewTask", f"{lexeme_id}:{uuid.uuid4().hex[:6]}",
                {"queue": q, "status": "open", "lexeme_id": lexeme_id, "steps": {},
                 "reopen_reason": reason, "created_at": _now()},
            )
            self.add_edge("QUEUED_FOR_REVIEW", lex, t, {"queue": q})
        return self.task(t)

    def resolve(self, task_id: str, reviewer: str, tag: str, lock_contested: bool = False,
                note: str = "") -> dict[str, Any]:
        """Final checklist step: set the tag, or lock the lexeme as CONTESTED.

        If a different reviewer has already resolved this lexeme with another tag,
        the lexeme is locked as CONTESTED automatically.
        """
        t = self.task(task_id)
        missing = [s for s in QUEUE_A_STEPS[:-1] if s not in t["steps"]]
        if missing:
            raise ReviewError(f"Complete these steps first: {missing}")
        Tag(tag)
        lex = f"Lexeme:{t['lexeme_id']}"
        prior = [e for e in self.edges("RESOLVED_BY", dst=lex)]
        disagree = any(p["tag"] != tag and p["reviewer"] != reviewer for p in prior)
        locked = "CONTESTED" if (lock_contested or disagree) else None
        with self.db:
            self.add_edge("RESOLVED_BY", task_id, lex,
                          {"reviewer": reviewer, "tag": tag, "note": note, "at": _now()})
            steps = {**t["steps"], "set_tag_or_lock": {"reviewer": reviewer, "tag": tag,
                                                        "locked": locked, "at": _now()}}
            self.upsert_node("ReviewTask", t["key"], {"steps": steps, "status": "resolved"})
            self.upsert_node(
                "Lexeme", t["lexeme_id"],
                {"tag": Tag.CONTESTED_ORIGIN.value if locked else tag, "locked": locked,
                 "reviewed_tag": tag},
            )
        return self.task(task_id)
