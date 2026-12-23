"""Graph store, overrides, CONTESTED lock, Cypher export and the Queue A review API."""

import pytest
from fastapi.testclient import TestClient

from verchol.api import app, set_store
from verchol.cypher import export_cypher
from verchol.store import QUEUE_A_STEPS, GraphStore, ReviewError


@pytest.fixture
def store(seed_rows):
    s = GraphStore()
    for r in seed_rows.values():
        s.ingest(r)
    return s


def test_queue_a_holds_expected_words(store):
    ids = sorted(t["lexeme_id"] for t in store.queue("QUEUE_A_CONVERGENCE_AND_SUBSTRATE"))
    assert ids == ["TC-01", "TC-04", "TC-06"]


def test_multi_hypothesis_ranks(store):
    ranks = sorted(e["hypothesis_rank"] for e in store.edges("DERIVED_FROM", src="Lexeme:TC-04"))
    assert ranks == [1, 2]


def test_override_must_be_discrete_and_reasoned(store):
    with pytest.raises(ReviewError):
        store.add_override("TC-02", "s3", "0.7", "looks abstract", "r1")
    with pytest.raises(ReviewError):
        store.add_override("TC-02", "s3", "0.5", "", "r1")
    evals = store.add_override("TC-02", "s4", "0.5", "no Sangam citation found", "r1", "PMurai")
    assert str(evals[0].score) == "4.53"
    assert store.node("Lexeme:TC-02")["tag"] == "PURE_NATIVE_DRAVIDIAN_LATER_COMPOUND"


def test_checklist_order_enforced(store):
    t = store.queue("QUEUE_A_CONVERGENCE_AND_SUBSTRATE")[0]["id"]
    with pytest.raises(ReviewError):
        store.complete_step(t, "separate_senses", "r1")
    with pytest.raises(ReviewError):
        store.resolve(t, "r1", "CONVERGENT_NATIVE")


def _finish(store, task_id, reviewer, tag):
    for step in QUEUE_A_STEPS[:-1]:
        store.complete_step(task_id, step, reviewer, note="ok")
    return store.resolve(task_id, reviewer, tag)


def test_reviewer_disagreement_locks_contested(store):
    t1 = store.queue("QUEUE_A_CONVERGENCE_AND_SUBSTRATE")[0]
    _finish(store, t1["id"], "r1", "CONVERGENT_NATIVE")
    lex = t1["lexeme_id"]
    assert store.node(f"Lexeme:{lex}")["locked"] is None
    t2 = store.reopen(lex, "second opinion")
    _finish(store, t2["id"], "r2", "INDO_ARYAN_LOANWORD")
    n = store.node(f"Lexeme:{lex}")
    assert n["locked"] == "CONTESTED" and n["tag"] == "CONTESTED_ORIGIN"
    store.re_evaluate(lex)  # the engine must not undo a reviewer lock
    assert store.node(f"Lexeme:{lex}")["tag"] == "CONTESTED_ORIGIN"


def test_cypher_export(store):
    cy = export_cypher(store)
    assert "MERGE (n:Lexeme {key: 'TC-04'})" in cy
    assert ":CONVERGES_WITH" in cy and "RE_BORROWED" in cy


def test_api_queue_a_flow(store):
    set_store(store)
    c = TestClient(app)
    tasks = c.get("/queues/QUEUE_A_CONVERGENCE_AND_SUBSTRATE").json()
    tid = next(t["id"] for t in tasks if t["lexeme_id"] == "TC-06")
    assert c.get("/checklist").json() == list(QUEUE_A_STEPS)
    for step in QUEUE_A_STEPS[:-1]:
        r = c.post(f"/tasks/{tid}/steps/{step}", json={"reviewer": "r1", "note": "checked"})
        assert r.status_code == 200, r.text
    r = c.post(f"/tasks/{tid}/resolve", json={"reviewer": "r1", "tag": "SUBSTRATE_CONVERGENT_NATIVE"})
    assert r.status_code == 200 and r.json()["status"] == "resolved"
    assert c.get("/lexemes/TC-06").json()["reviewed_tag"] == "SUBSTRATE_CONVERGENT_NATIVE"
    assert c.post(f"/tasks/{tid}/steps/inspect_root_cluster", json={"reviewer": "r1"}).status_code == 422
