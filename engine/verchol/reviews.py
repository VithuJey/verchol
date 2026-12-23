"""The owner's decisions on unclear roots: an append-only JSONL file (DECISIONS.md D-17)."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from .origin import Label

ALLOWED = {Label.TAMIL, Label.DRAVIDIAN, Label.FOREIGN, Label.HYBRID, Label.UNCLEAR}


class ReviewLog:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def read(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        with self.path.open(encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    def add(self, id: str, label: str, reason: str, reviewer: str, language: str = "") -> dict[str, Any]:
        """Append one decision. ``unclear`` withdraws an earlier one; nothing is ever rewritten."""
        if Label(label) not in ALLOWED:
            raise ValueError(f"A review cannot set {label!r}")
        if not reason.strip() or not reviewer.strip():
            raise ValueError("A review needs a reason and a reviewer")
        record = {"id": id, "label": label, "reason": reason.strip(), "reviewer": reviewer.strip(),
                  "date": date.today().isoformat()}
        if language.strip():
            record["language"] = language.strip()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record
