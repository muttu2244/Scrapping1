// Q6 — Wildcard and unowned identities.
//
// The boring findings that cause most incidents. Two fixes against the original
// sketch: `resource_scope` lives on the Role, not the Permission, and the
// ordering puts UNOWNED first so the register reads correctly.
//
// No parameters.

MATCH (i:Identity)-[:HAS_ROLE]->(role:Role)-[:GRANTS]->(p:Permission)-[:ON]->(r:Resource)
WHERE p.wildcard = true OR role.resource_scope = '*'
OPTIONAL MATCH (i)-[:OWNS]->(team:Team)
WITH i, collect(DISTINCT p.action) AS actions,
        collect(DISTINCT r.name)[0..5] AS scope_sample,
        count(DISTINCT r) AS scope_count,
        coalesce(team.name, 'UNOWNED') AS owner
RETURN i.name     AS identity,
       i.kind     AS kind,
       i.last_used AS last_used,
       actions,
       scope_sample,
       scope_count,
       owner
ORDER BY CASE WHEN owner = 'UNOWNED' THEN 0 ELSE 1 END,
         scope_count DESC,
         identity ASC;
