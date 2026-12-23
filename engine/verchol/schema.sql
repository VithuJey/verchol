-- Property graph on SQLite. Mirrors schema.cypher (Neo4j / Memgraph).
CREATE TABLE IF NOT EXISTS nodes (
    id    TEXT PRIMARY KEY,          -- "<Label>:<key>"
    label TEXT NOT NULL,             -- Lexeme | Root | Morpheme | Sense | GateEvaluation | ExternalForm | ReviewTask
    key   TEXT NOT NULL,
    props TEXT NOT NULL DEFAULT '{}' -- JSON
);
CREATE UNIQUE INDEX IF NOT EXISTS nodes_label_key ON nodes(label, key);

CREATE TABLE IF NOT EXISTS edges (
    id    TEXT PRIMARY KEY,
    type  TEXT NOT NULL,             -- DERIVED_FROM | HAS_MORPHEME | COGNATE_ROOT_IN | HAS_SENSE |
                                     -- EVALUATED_BY | CONVERGES_WITH | QUEUED_FOR_REVIEW | RESOLVED_BY
    src   TEXT NOT NULL REFERENCES nodes(id),
    dst   TEXT NOT NULL REFERENCES nodes(id),
    props TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS edges_src ON edges(src, type);
CREATE INDEX IF NOT EXISTS edges_dst ON edges(dst, type);

-- Reviewer gate overrides: discrete values only, always with a reason (append-only audit log).
CREATE TABLE IF NOT EXISTS overrides (
    lexeme_id  TEXT NOT NULL,
    gate       TEXT NOT NULL,        -- s1 | t_a | t_b | s3 | s4 | g5
    value      TEXT NOT NULL,
    reason     TEXT NOT NULL,
    reviewer   TEXT NOT NULL,
    source     TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
