// Q2 — Prompt-injection exposure: agents reachable from untrusted input that
// can write.
//
// This is the query most tools cannot ask, because they do not model agents as
// identities. Note the action predicate: real exports write `db.write` and
// `bucket.delete`, not the bare verb, so a plain `IN ['write']` misses them.
//
// No parameters.

MATCH (a:Agent {trusted_input: false})-[:CAN_CALL]->(t:Tool)-[:HOLDS]->(i:Identity)
MATCH (i)-[:HAS_ROLE|CAN_ASSUME*1..4]->(role:Role)
MATCH (role)-[:GRANTS]->(perm:Permission)-[:ON]->(r:Resource)
WHERE perm.wildcard = true
   OR perm.action IN ['write', 'delete', 'admin', '*', 'owner', 'setIamPolicy']
   OR perm.action ENDS WITH '.write'
   OR perm.action ENDS WITH '.delete'
   OR perm.action CONTAINS 'admin'
RETURN a.name                            AS agent,
       a.inputs                          AS untrusted_inputs,
       collect(DISTINCT t.name)          AS tools,
       collect(DISTINCT r.name)          AS writable_resources,
       collect(DISTINCT perm.action)     AS actions
ORDER BY size(writable_resources) DESC, agent ASC;
