import json
import sys
from pathlib import Path

import pytest

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
SEED = ENGINE.parent / "data" / "seed" / "benchmarks.jsonl"


@pytest.fixture
def seed_rows() -> dict[str, dict]:
    rows = [json.loads(l) for l in SEED.read_text(encoding="utf-8").splitlines() if l.strip()]
    return {r["id"]: r for r in rows}


def word(**kw) -> dict:
    """A minimal native-looking lexeme; override fields per test."""
    base = {
        "id": "X", "form": "சொல்",
        "hypotheses": [{"rank": 1, "root": "சொல்", "native_derivatives": ["a", "b"],
                        "cognates": [{"language": "Malayalam", "branch": "South"},
                                     {"language": "Kannada", "branch": "South"}],
                        "suffix_native": None}],
        "senses": [{"gloss": "word", "grounding": "concrete"}],
        "attestation": "sangam",
    }
    base.update(kw)
    return base
