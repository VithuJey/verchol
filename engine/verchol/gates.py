"""Evidence -> discrete gate sub-scores.

Automated rules only ever emit the discrete steps from the brief
(0.0 / 0.5 / 0.75 / 0.85 / 1.0 ...). Reviewers change a score by overriding
the *evidence* or the gate value with a recorded reason (see ``store.py``).
"""

from __future__ import annotations

from decimal import Decimal

from .config import EngineConfig
from .models import (
    Attestation,
    G5Class,
    GateScores,
    Grounding,
    Hypothesis,
    IARelation,
    LexemeEvidence,
    PieRoot,
)

D = Decimal
ONE, HALF, ZERO = D("1.0"), D("0.5"), D("0.0")

G5_SCORES: dict[G5Class, Decimal] = {
    G5Class.NO_COLLISION: D("1.0"),
    G5Class.SUBSTRATE_REVERSE_BORROWING: D("0.85"),
    G5Class.COLLISION_DETECTED: D("0.60"),
    G5Class.SUBSTRATE_AMBIGUOUS: D("0.50"),
    G5Class.UNCLASSIFIED_SUBSTRATE_OR_LOAN: D("0.25"),
    G5Class.IA_LOAN_DEPENDENT: D("0.0"),
}


def gate1(h: Hypothesis) -> Decimal:
    """Internal morphological productivity."""
    n = len(set(h.native_derivatives))
    if n >= 2:
        return ONE
    if n == 1:
        return HALF
    return ZERO


def tier_a(h: Hypothesis) -> Decimal:
    """Bare root attested in sister Dravidian languages (full derived word NOT required, TB-02).

    1.0 = cognates in >= 2 sister languages; 0.5 = exactly one; 0.0 = none.
    """
    langs = {c.language for c in h.cognates if c.language.lower() != "tamil"}
    if len(langs) >= 2:
        return ONE
    if len(langs) == 1:
        return HALF
    return ZERO


def tier_b(h: Hypothesis, t_a: Decimal) -> Decimal:
    """Suffix / tail is a native Tamil formation.

    A bare word (no suffix, suffix_native=None) has nothing to test, so Tier B
    follows Tier A: it passes only if the root itself is Dravidian. Otherwise a
    bare loanword would get a free 0.35 (DECISIONS.md D-05).
    """
    if h.suffix_native is None:
        return ONE if t_a > ZERO else ZERO
    return ONE if h.suffix_native else ZERO


def gate3(ev: LexemeEvidence) -> Decimal:
    """Concrete-to-abstract grounding: the best-grounded *Tamil* sense wins."""
    tamil = [s for s in ev.senses if s.language_scope == "Tamil"]
    if any(s.grounding == Grounding.CONCRETE for s in tamil):
        return ONE
    if any(s.grounding == Grounding.METAPHORICAL_OR_DIALECTAL for s in tamil):
        return HALF
    return ZERO


def gate4(ev: LexemeEvidence, h: Hypothesis, cfg: EngineConfig) -> Decimal:
    """Phonotactics + attestation. Contracted compounds are capped (EC-G5-03)."""
    if not ev.phonotactics_valid:
        return ZERO
    if ev.attestation in (Attestation.SANGAM, Attestation.CLASSICAL):
        base = ONE
    else:
        base = HALF  # valid later/regional coinage, or not yet attested
    if h.contracted:
        return min(base, cfg.contracted_s4_cap)
    return base


def gate5_class(ev: LexemeEvidence, s1: Decimal, t_a: Decimal) -> G5Class:
    """Classify the Indo-Aryan relationship. Worst-case IA form decides."""
    if not ev.ia_forms:
        return G5Class.NO_COLLISION
    weak_native = t_a == ZERO and s1 == ZERO
    order = list(G5Class)  # declared best -> worst
    worst = G5Class.NO_COLLISION
    for ia in ev.ia_forms:
        if ia.pie_root == PieRoot.NO:
            cls = (
                G5Class.UNCLASSIFIED_SUBSTRATE_OR_LOAN
                if weak_native
                else G5Class.SUBSTRATE_REVERSE_BORROWING
            )
        elif ia.relation == IARelation.OVERLAP:
            cls = G5Class.COLLISION_DETECTED
        elif ia.pie_root == PieRoot.YES:  # relation == SOURCE
            cls = G5Class.IA_LOAN_DEPENDENT
        else:  # SOURCE + UNKNOWN
            cls = G5Class.SUBSTRATE_AMBIGUOUS
        if order.index(cls) > order.index(worst):
            worst = cls
    return worst


def score_gates(
    ev: LexemeEvidence,
    h: Hypothesis,
    cfg: EngineConfig,
    overrides: dict[str, Decimal] | None = None,
    g5_override: G5Class | None = None,
) -> GateScores:
    o = overrides or {}
    s1 = o.get("s1", gate1(h))
    t_a = o.get("t_a", tier_a(h))
    t_b = o.get("t_b", tier_b(h, t_a))
    s2 = o.get("s2", cfg.w_ta * t_a + cfg.w_tb * t_b)
    s3 = o.get("s3", gate3(ev))
    s4 = o.get("s4", gate4(ev, h, cfg))
    g5 = g5_override or gate5_class(ev, s1, t_a)
    s5 = o.get("s5", G5_SCORES[g5])
    return GateScores(s1=s1, s2=s2, t_a=t_a, t_b=t_b, s3=s3, s4=s4, s5=s5, g5=g5)
