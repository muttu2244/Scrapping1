// Q3 — Dormant but privileged: the leaked-key class.
//
// An identity nobody uses is an identity nobody watches. If it can also write,
// it is the cheapest path into the estate.
//
// Parameters: $days (default 90)

MATCH (i:Identity)
WHERE i.last_used IS NULL
   OR date(i.last_used) < date() - duration({days: $days})
MATCH (i)-[:HAS_ROLE]->(:Role)-[:GRANTS]->(p:Permission)-[:ON]->(r:Resource)
WHERE p.wildcard = true
   OR p.action IN ['write', 'delete', 'admin', '*', 'owner', 'setIamPolicy']
   OR p.action ENDS WITH '.write'
   OR p.action ENDS WITH '.delete'
   OR p.action CONTAINS 'admin'
RETURN i.name                          AS identity,
       i.kind                          AS kind,
       i.last_used                     AS last_used,
       coalesce(i.owner, 'UNOWNED')    AS owner,
       collect(DISTINCT p.action)      AS privileged_actions,
       collect(DISTINCT r.name)[0..5]  AS sample_resources,
       count(DISTINCT r)               AS resource_count
ORDER BY resource_count DESC, identity ASC;
