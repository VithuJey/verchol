"""Verchol (வேர்ச்சொல்): a root-first etymological engine for Tamil."""

from .classify import evaluate, evaluate_hypothesis, weighted_score
from .config import BRIEF_LITERAL_CONFIG, DEFAULT_CONFIG, EngineConfig
from .ingest import lexeme_from_dict, load_jsonl
from .models import G5Class, Queue, Tag

__version__ = "0.1.0"
__all__ = [
    "evaluate", "evaluate_hypothesis", "weighted_score", "EngineConfig", "DEFAULT_CONFIG",
    "BRIEF_LITERAL_CONFIG", "lexeme_from_dict", "load_jsonl", "G5Class", "Queue", "Tag",
]
