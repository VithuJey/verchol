// Verchol property-graph schema for Neo4j 5 / Memgraph.
// The SQLite store (verchol/schema.sql) mirrors this; `verchol export-cypher` emits MERGE statements.

CREATE CONSTRAINT lexeme_id IF NOT EXISTS FOR (n:Lexeme) REQUIRE n.key IS UNIQUE;
CREATE CONSTRAINT root_form IF NOT EXISTS FOR (n:Root) REQUIRE n.key IS UNIQUE;
CREATE CONSTRAINT morpheme_form IF NOT EXISTS FOR (n:Morpheme) REQUIRE n.key IS UNIQUE;
CREATE CONSTRAINT sense_key IF NOT EXISTS FOR (n:Sense) REQUIRE n.key IS UNIQUE;
CREATE CONSTRAINT gate_eval_key IF NOT EXISTS FOR (n:GateEvaluation) REQUIRE n.key IS UNIQUE;
CREATE CONSTRAINT external_form_key IF NOT EXISTS FOR (n:ExternalForm) REQUIRE n.key IS UNIQUE;
CREATE CONSTRAINT review_task_key IF NOT EXISTS FOR (n:ReviewTask) REQUIRE n.key IS UNIQUE;

CREATE INDEX lexeme_tag IF NOT EXISTS FOR (n:Lexeme) ON (n.tag);
CREATE INDEX lexeme_form IF NOT EXISTS FOR (n:Lexeme) ON (n.form);
CREATE INDEX review_queue IF NOT EXISTS FOR (n:ReviewTask) ON (n.queue, n.status);
CREATE INDEX gate_eval_current IF NOT EXISTS FOR (n:GateEvaluation) ON (n.current);

// Edge properties
//   (:Lexeme)-[:DERIVED_FROM {hypothesis_rank, derivation_path}]->(:Root)       many per lexeme, ranked
//   (:Lexeme)-[:HAS_MORPHEME {role, hypothesis_rank}]->(:Morpheme)
//   (:Root)-[:COGNATE_ROOT_IN {branch}]->(:ExternalForm {kind:'cognate'})
//   (:Lexeme|ExternalForm)-[:HAS_SENSE]->(:Sense)                                senses never merged across languages
//   (:Lexeme)-[:EVALUATED_BY {hypothesis_rank}]->(:GateEvaluation)
//   (:Lexeme)-[:CONVERGES_WITH {relation_kind, direction}]->(:ExternalForm {kind:'indo_aryan'})
//         relation_kind: COLLISION | SUBSTRATE | LOAN_SOURCE | RE_BORROWED
//   (:Lexeme)-[:QUEUED_FOR_REVIEW {queue}]->(:ReviewTask)
//   (:ReviewTask)-[:RESOLVED_BY {reviewer, tag, note, at}]->(:Lexeme)
