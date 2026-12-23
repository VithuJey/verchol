"""Tie-breakers TB-01..04 and substrate edge cases EC-G5-01..05."""

from decimal import Decimal

from conftest import word
from verchol import BRIEF_LITERAL_CONFIG, evaluate, lexeme_from_dict
from verchol.models import Queue, Tag
from verchol.store import GraphStore

QA = Queue.QUEUE_A_CONVERGENCE_AND_SUBSTRATE


def top(raw, cfg=None):
    ev = lexeme_from_dict(raw)
    return evaluate(ev, cfg)[0] if cfg else evaluate(ev)[0]


REVERSE = [{"form": "x", "language": "Sanskrit", "relation": "overlap", "pie_root": "no"}]


# EC-G5-01: reverse borrowing + s2 >= 0.75 -> SUBSTRATE_CONVERGENT_NATIVE
def test_ec_g5_01_reverse_strong_root():
    r = top(word(ia_forms=REVERSE))
    assert r.gates.s2 >= Decimal("0.75")
    assert r.tag == Tag.SUBSTRATE_CONVERGENT_NATIVE and r.queue == QA


# EC-G5-02: reverse borrowing + s2 < 0.40 -> SUBSTRATE_AMBIGUOUS
def test_ec_g5_02_reverse_weak_root():
    raw = word(ia_forms=REVERSE)
    h = raw["hypotheses"][0]
    h["cognates"] = [{"language": "Malayalam", "branch": "South"}]  # tA = 0.5
    h["suffix_native"] = False                                      # tB = 0 -> s2 = 0.325
    r = top(raw)
    assert r.gates.s2 < Decimal("0.40")
    assert r.tag == Tag.SUBSTRATE_AMBIGUOUS and r.queue == QA


# EC-G5-03: contracted compound caps s4 at 0.75 and routes to Queue A (even with NO_COLLISION)
def test_ec_g5_03_contracted_cap():
    raw = word()
    raw["hypotheses"][0]["contracted"] = True
    r = top(raw)
    assert r.gates.s4 == Decimal("0.75")
    assert r.queue == QA


# EC-G5-04: divergent Tamil / Sanskrit senses become separate Sense nodes
def test_ec_g5_04_divergent_senses_not_merged():
    raw = word(
        id="EC4",
        senses=[{"gloss": "palm sap, toddy", "grounding": "concrete"},
                {"gloss": "water", "grounding": "concrete", "language_scope": "Sanskrit"}],
        ia_forms=[{"form": "nīra", "language": "Sanskrit", "relation": "overlap", "pie_root": "no"}],
    )
    s = GraphStore()
    s.ingest(raw)
    senses = s.nodes("Sense")
    assert {x["gloss"] for x in senses} == {"palm sap, toddy", "water"}
    owners = {s.node(e["src"])["label"] for e in s.edges("HAS_SENSE")}
    assert owners == {"Lexeme", "ExternalForm"}


# EC-G5-05: re-borrowed loop keeps DERIVED_FROM and adds CONVERGES_WITH RE_BORROWED
def test_ec_g5_05_reborrowed_loop(seed_rows):
    s = GraphStore()
    s.ingest(seed_rows["TC-04"])
    lex = "Lexeme:TC-04"
    assert len(s.edges("DERIVED_FROM", src=lex)) == 2
    cw = s.edges("CONVERGES_WITH", src=lex)
    assert [e["relation_kind"] for e in cw] == ["RE_BORROWED"]


# TB-01: G1 + G2 pass overrides a surface collision
def test_tb_01_collision_does_not_make_loan():
    r = top(word(ia_forms=[{"form": "x", "language": "Pali", "relation": "overlap", "pie_root": "unknown"}]))
    assert r.tag == Tag.CONVERGENT_NATIVE


# TB-01 against an IA-dependent etymology: neutral mode contests, literal mode keeps native
def test_tb_01_ia_dependent_neutral_vs_literal():
    raw = word(ia_forms=[{"form": "x", "language": "Sanskrit", "relation": "source", "pie_root": "yes"}])
    assert top(raw).tag == Tag.CONTESTED_ORIGIN
    assert top(raw, BRIEF_LITERAL_CONFIG).tag == Tag.CONVERGENT_NATIVE
    assert top(raw).queue == top(raw, BRIEF_LITERAL_CONFIG).queue == QA


# TB-02: no penalty because distant languages lack the full derived word (only the root is checked)
def test_tb_02_root_continuity():
    raw = word()
    raw["hypotheses"][0]["cognates"] = [{"language": "Malayalam", "branch": "South"},
                                        {"language": "Kurukh", "branch": "North", "form": ""}]
    assert top(raw).gates.t_a == Decimal("1.0")


# TB-03: concrete sense + strong root without early attestation -> later native coinage
def test_tb_03_later_compound():
    r = top(word(attestation="later"))
    assert r.tag == Tag.PURE_NATIVE_DRAVIDIAN_LATER_COMPOUND


# TB-04: native suffix on a non-Dravidian stem -> ADAPTED_LOANWORD, Queue D
def test_tb_04_adapted_loan():
    raw = word()
    h = raw["hypotheses"][0]
    h.update(cognates=[], native_derivatives=[], suffixes=["-ஆக்கு"], suffix_native=True)
    r = top(raw)
    assert r.tag == Tag.ADAPTED_LOANWORD and r.queue == Queue.QUEUE_D_HYBRID_LOAN


def test_bare_loanword_gets_no_tier_b_credit():
    raw = word()
    raw["hypotheses"][0].update(cognates=[], native_derivatives=[])
    assert top(raw).gates.t_b == Decimal("0")


def test_weak_root_against_overlap_is_contested():
    raw = word(ia_forms=[{"form": "x", "language": "Pali", "relation": "overlap", "pie_root": "unknown"}])
    raw["hypotheses"][0]["cognates"] = [{"language": "Malayalam", "branch": "South"}]
    r = top(raw)
    assert r.tag == Tag.CONTESTED_ORIGIN and r.queue == QA
