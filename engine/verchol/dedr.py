"""Tier A cognate lookup from extracted DEDR records (``data/dedr/*.jsonl``).

One record per line::

    {"entry": "<DEDR number>", "url": "<entry URL>",
     "forms": [{"language": "Tamil", "branch": "South", "form": "<transliterated>"}, ...]}

Forms marked ``"doubtful": true`` (DEDR's "?") are never used. Entries marked
``"appendix": true`` are groups DEDR itself calls non-Dravidian: a match there
is flagged and never supplies cognates.

A root is matched against the Tamil forms of each entry. Choosing between
homonymous entries is a linguistic call, so an ambiguous root is flagged and
left alone; a hypothesis can pin one with ``"dedr_entry"``.
"""

from __future__ import annotations

import json
import unicodedata
from dataclasses import replace
from pathlib import Path
from typing import Any

from .models import Citation, Cognate, Hypothesis, LexemeEvidence
from .translit import translit


def dedr_key(form: str) -> str:
    # DEDR prints r\u0324 for ழ where ISO 15919 has ḻ.
    form = unicodedata.normalize("NFC", form).replace("r\u0324", "ḻ")
    return form.strip().strip("-").lower()


class DedrLexicon:
    def __init__(self, records: list[dict[str, Any]]):
        self.entries: dict[str, dict[str, Any]] = {}
        self.by_tamil: dict[str, list[str]] = {}
        for r in records:
            n = str(r["entry"])
            if n in self.entries:
                raise ValueError(f"duplicate DEDR entry {n}")
            self.entries[n] = r
            for f in r["forms"]:
                if f["language"] == "Tamil" and not f.get("doubtful"):
                    hits = self.by_tamil.setdefault(dedr_key(f["form"]), [])
                    if n not in hits:
                        hits.append(n)

    @classmethod
    def load(cls, path: str | Path) -> DedrLexicon:
        p = Path(path)
        files = sorted(p.glob("*.jsonl")) if p.is_dir() else [p]
        records = [
            json.loads(line)
            for f in files
            for line in f.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if not records:
            raise ValueError(f"no DEDR records in {p}")
        return cls(records)

    def find(self, root: str) -> list[str]:
        """Entry numbers whose Tamil forms include ``root`` (Tamil script or transliterated)."""
        return list(self.by_tamil.get(dedr_key(translit(root)), []))

    def cognates(self, entry: str) -> tuple[Cognate, ...]:
        r = self.entries[entry]
        cite = Citation(source=f"DEDR {entry}", url=r.get("url", ""))
        return tuple(
            Cognate(language=f["language"], branch=f["branch"], form=f["form"], citation=cite)
            for f in r["forms"]
            if f["language"] != "Tamil" and not f.get("doubtful")
        )

    def apply(self, ev: LexemeEvidence) -> tuple[LexemeEvidence, dict[int, str]]:
        """Replace each hypothesis' cognates with DEDR's where one entry matches.

        Returns the new evidence and, per hypothesis rank, what the lookup did.
        Without a single match the supplied cognates are kept.
        """
        hyps: list[Hypothesis] = []
        flags: dict[int, str] = {}
        for h in ev.hypotheses:
            if h.dedr_entry:
                if h.dedr_entry not in self.entries:
                    raise ValueError(f"{ev.id}: DEDR entry {h.dedr_entry} is not in the lexicon")
                hits = [h.dedr_entry]
            else:
                hits = self.find(h.root)
            if hits and all(self.entries[n].get("appendix") for n in hits):
                flags[h.rank] = "DEDR_NON_DRAVIDIAN:" + ",".join(hits)
            elif len(hits) == 1:
                h = replace(h, cognates=self.cognates(hits[0]))
                flags[h.rank] = f"DEDR:{hits[0]}"
            elif hits:
                flags[h.rank] = "DEDR_AMBIGUOUS:" + ",".join(hits)
            else:
                flags[h.rank] = "DEDR_NOT_FOUND"
            hyps.append(h)
        return replace(ev, hypotheses=hyps), flags
