// Review queue templates. Parameters: $queue, $limit.

// Queue A — convergence and substrate (highest priority). Shows the root cluster,
// cognates and external IA forms a reviewer needs for the 5-step checklist.
MATCH (l:Lexeme)-[:QUEUED_FOR_REVIEW]->(t:ReviewTask {queue: 'QUEUE_A_CONVERGENCE_AND_SUBSTRATE', status: 'open'})
OPTIONAL MATCH (l)-[d:DERIVED_FROM]->(r:Root)
OPTIONAL MATCH (r)-[:COGNATE_ROOT_IN]->(c:ExternalForm)
OPTIONAL MATCH (l)-[cw:CONVERGES_WITH]->(x:ExternalForm)
RETURN l.key AS lexeme, l.form AS form, l.score AS score, l.tag AS tag, t.key AS task,
       collect(DISTINCT {rank: d.hypothesis_rank, root: r.form, path: d.derivation_path}) AS hypotheses,
       collect(DISTINCT c.language) AS cognate_languages,
       collect(DISTINCT {form: x.form, language: x.language, kind: cw.relation_kind}) AS external
ORDER BY toFloat(l.score) DESC
LIMIT $limit;

// Queue B — root/suffix boundary; Queue C — semantic/dialect; Queue D — hybrid loans.
MATCH (l:Lexeme)-[:QUEUED_FOR_REVIEW]->(t:ReviewTask {queue: $queue, status: 'open'})
MATCH (l)-[:EVALUATED_BY]->(g:GateEvaluation {current: true})
RETURN l.key AS lexeme, l.form AS form, g.hypothesis_rank AS rank, g.score AS score,
       g.tag AS tag, g.reasons AS reasons, t.key AS task
ORDER BY l.key, g.hypothesis_rank
LIMIT $limit;

// Lexemes whose reviewers disagreed (CONTESTED lock).
MATCH (t:ReviewTask)-[res:RESOLVED_BY]->(l:Lexeme {locked: 'CONTESTED'})
RETURN l.key AS lexeme, l.form AS form, collect({reviewer: res.reviewer, tag: res.tag}) AS rulings;

// Re-borrowed loops: native root AND an IA convergence kept side by side (EC-G5-05).
MATCH (r:Root)<-[:DERIVED_FROM]-(l:Lexeme)-[:CONVERGES_WITH {relation_kind: 'RE_BORROWED'}]->(x:ExternalForm)
RETURN l.form AS lexeme, collect(DISTINCT r.form) AS native_roots, x.language + ' ' + x.form AS via;
