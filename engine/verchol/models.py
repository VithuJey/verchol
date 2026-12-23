"""Core types for the 5-gate Dravidian root-first engine.

Gate *inputs* are evidence (what a source or a reviewer says). Gate *scores*
are derived from evidence by fixed rules in ``gates.py``, so every score can be
traced back to a cited fact.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum


class G5Class(str, Enum):
    NO_COLLISION = "NO_COLLISION"
    SUBSTRATE_REVERSE_BORROWING = "SUBSTRATE_REVERSE_BORROWING"
    COLLISION_DETECTED = "COLLISION_DETECTED"
    SUBSTRATE_AMBIGUOUS = "SUBSTRATE_AMBIGUOUS"
    UNCLASSIFIED_SUBSTRATE_OR_LOAN = "UNCLASSIFIED_SUBSTRATE_OR_LOAN"
    IA_LOAN_DEPENDENT = "IA_LOAN_DEPENDENT"


class Tag(str, Enum):
    PURE_NATIVE_DRAVIDIAN = "PURE_NATIVE_DRAVIDIAN"
    PURE_NATIVE_DRAVIDIAN_LATER_COMPOUND = "PURE_NATIVE_DRAVIDIAN_LATER_COMPOUND"
    CONVERGENT_NATIVE = "CONVERGENT_NATIVE"
    SUBSTRATE_CONVERGENT_NATIVE = "SUBSTRATE_CONVERGENT_NATIVE"
    SUBSTRATE_AMBIGUOUS = "SUBSTRATE_AMBIGUOUS"
    ADAPTED_LOANWORD = "ADAPTED_LOANWORD"
    INDO_ARYAN_LOANWORD = "INDO_ARYAN_LOANWORD"
    UNCLASSIFIED_SUBSTRATE_OR_LOAN = "UNCLASSIFIED_SUBSTRATE_OR_LOAN"
    # Added by Verchol (not in the brief): see docs/DECISIONS.md
    CONTESTED_ORIGIN = "CONTESTED_ORIGIN"
    NEEDS_REVIEW = "NEEDS_REVIEW"


class Queue(str, Enum):
    QUEUE_A_CONVERGENCE_AND_SUBSTRATE = "QUEUE_A_CONVERGENCE_AND_SUBSTRATE"
    QUEUE_B_ROOT_SUFFIX_BOUNDARY = "QUEUE_B_ROOT_SUFFIX_BOUNDARY"
    QUEUE_C_SEMANTIC_DIALECT = "QUEUE_C_SEMANTIC_DIALECT"
    QUEUE_D_HYBRID_LOAN = "QUEUE_D_HYBRID_LOAN"


class Grounding(str, Enum):
    """Gate 3 evidence: what the earliest or dialectal sense anchors in."""

    CONCRETE = "concrete"  # physical, bodily, domestic, environmental
    METAPHORICAL_OR_DIALECTAL = "metaphorical_or_dialectal"
    BORROWED_ABSTRACT = "borrowed_abstract"  # ritual/technical sense only


class Attestation(str, Enum):
    """Gate 4 evidence: earliest attestation of the root or word."""

    SANGAM = "sangam"
    CLASSICAL = "classical"
    LATER = "later"  # medieval, modern, regional, spoken
    NONE = "none"


class IARelation(str, Enum):
    """Gate 5 evidence: how the Tamil word relates to an Indo-Aryan form."""

    OVERLAP = "overlap"  # resemblance; no claim that Tamil took it from IA
    SOURCE = "source"  # the Tamil form is claimed to come from the IA form


class PieRoot(str, Enum):
    """Does the Indo-Aryan counterpart have a clear Proto-Indo-European root?"""

    YES = "yes"
    NO = "no"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Citation:
    source: str  # e.g. "DEDR 1110", "MTL p.2344", "brief"
    note: str = ""
    url: str = ""


@dataclass(frozen=True)
class Cognate:
    language: str  # e.g. "Malayalam"
    branch: str  # "South", "South-Central", "Central", "North"
    form: str = ""
    citation: Citation | None = None


@dataclass(frozen=True)
class IAForm:
    form: str  # e.g. "nīra"
    language: str  # "Sanskrit", "Pali", "Sinhala"
    relation: IARelation
    pie_root: PieRoot
    gloss: str = ""
    citation: Citation | None = None


@dataclass(frozen=True)
class SenseEvidence:
    gloss: str
    grounding: Grounding
    language_scope: str = "Tamil"  # "Tamil", "Sanskrit", "Pali"... (EC-G5-04)
    dialect: str = ""  # e.g. "Jaffna"
    citation: Citation | None = None


@dataclass(frozen=True)
class Hypothesis:
    """One candidate decomposition w -> <r, sigma>."""

    rank: int
    root: str  # r, e.g. "பொள்"
    allomorphs: tuple[str, ...] = ()  # e.g. ("பொக்-",)
    suffixes: tuple[str, ...] = ()  # sigma (derivational / compound tail)
    derivation_path: str = ""  # human-readable, e.g. "பூ + செய் -> பூசை"
    native_derivatives: tuple[str, ...] = ()  # Gate 1 evidence
    cognates: tuple[Cognate, ...] = ()  # Gate 2 Tier A evidence
    suffix_native: bool | None = None  # Gate 2 Tier B; None = no suffix
    contracted: bool = False  # fused/contracted compound (EC-G5-03)
    citation: Citation | None = None
    dedr_entry: str = ""  # pins one of several homonymous DEDR entries


@dataclass
class LexemeEvidence:
    id: str  # e.g. "TC-01"
    form: str  # surface form, e.g. "பொக்கணி"
    translit: str = ""
    inflections: tuple[str, ...] = ()  # stripped before evaluation, e.g. ("-கள்",)
    hypotheses: list[Hypothesis] = field(default_factory=list)
    senses: list[SenseEvidence] = field(default_factory=list)
    phonotactics_valid: bool = True
    attestation: Attestation = Attestation.NONE
    ia_forms: list[IAForm] = field(default_factory=list)
    re_borrowed: bool = False  # Dravidian -> IA -> Tamil loop (EC-G5-05)
    notes: str = ""


@dataclass(frozen=True)
class GateScores:
    s1: Decimal
    s2: Decimal
    t_a: Decimal
    t_b: Decimal
    s3: Decimal
    s4: Decimal
    s5: Decimal
    g5: G5Class


@dataclass(frozen=True)
class Evaluation:
    lexeme_id: str
    hypothesis_rank: int
    gates: GateScores
    score: Decimal  # 0.00 - 5.00, rounded half-up to 2 dp
    tag: Tag
    queue: Queue | None
    reasons: tuple[str, ...]  # rule ids that fired, in order (audit trail)
