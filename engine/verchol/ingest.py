"""Load lexeme evidence from JSONL (one lexeme per line)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterator

from .models import (
    Attestation,
    Citation,
    Cognate,
    Grounding,
    Hypothesis,
    IAForm,
    IARelation,
    LexemeEvidence,
    PieRoot,
    SenseEvidence,
)


def _cite(d: dict[str, Any] | None) -> Citation | None:
    if not d:
        return None
    return Citation(source=d["source"], note=d.get("note", ""), url=d.get("url", ""))


def lexeme_from_dict(d: dict[str, Any]) -> LexemeEvidence:
    hyps = [
        Hypothesis(
            rank=h["rank"],
            root=h["root"],
            allomorphs=tuple(h.get("allomorphs", [])),
            suffixes=tuple(h.get("suffixes", [])),
            derivation_path=h.get("derivation_path", ""),
            native_derivatives=tuple(h.get("native_derivatives", [])),
            cognates=tuple(
                Cognate(
                    language=c["language"],
                    branch=c["branch"],
                    form=c.get("form", ""),
                    citation=_cite(c.get("citation")),
                )
                for c in h.get("cognates", [])
            ),
            suffix_native=h.get("suffix_native"),
            contracted=h.get("contracted", False),
            citation=_cite(h.get("citation")),
            dedr_entry=str(h.get("dedr_entry", "")),
        )
        for h in d.get("hypotheses", [])
    ]
    return LexemeEvidence(
        id=d["id"],
        form=d["form"],
        translit=d.get("translit", ""),
        inflections=tuple(d.get("inflections", [])),
        hypotheses=hyps,
        senses=[
            SenseEvidence(
                gloss=s["gloss"],
                grounding=Grounding(s["grounding"]),
                language_scope=s.get("language_scope", "Tamil"),
                dialect=s.get("dialect", ""),
                citation=_cite(s.get("citation")),
            )
            for s in d.get("senses", [])
        ],
        phonotactics_valid=d.get("phonotactics_valid", True),
        attestation=Attestation(d.get("attestation", "none")),
        ia_forms=[
            IAForm(
                form=i["form"],
                language=i["language"],
                relation=IARelation(i["relation"]),
                pie_root=PieRoot(i["pie_root"]),
                gloss=i.get("gloss", ""),
                citation=_cite(i.get("citation")),
            )
            for i in d.get("ia_forms", [])
        ],
        re_borrowed=d.get("re_borrowed", False),
        notes=d.get("notes", ""),
    )


def load_jsonl(path: str | Path) -> Iterator[LexemeEvidence]:
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line or line.startswith("//"):
                continue
            try:
                yield lexeme_from_dict(json.loads(line))
            except (KeyError, ValueError) as e:
                raise ValueError(f"{path}:{n}: {e}") from e
