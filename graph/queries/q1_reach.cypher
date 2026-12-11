// Q1 — What can this identity reach, and how far?
//
// The core simulation. Shortest path per crown jewel, cycle-safe, capped at six
// hops. The UI takes the first row per resource; scripts/engine.py returns the
// same thing by construction.
//
// Parameter: $identityId

MATCH (i:Identity {id: $identityId})
MATCH p = (i)-[:HAS_ROLE|CAN_ASSUME|CAN_CALL|HOLDS|GRANTS|ON*1..6]->(r:Resource)
WHERE r.sensitivity IN ['pii', 'regulated']
  AND all(n IN nodes(p)[1..-1] WHERE NOT n:Resource)   // terminal node is the resource
RETURN r.name          AS resource,
       r.kind          AS kind,
       r.sensitivity   AS sensitivity,
       length(p)       AS hops,
       [n IN nodes(p) | coalesce(n.name, n.id)]        AS path,
       [rel IN relationships(p) | rel.evidence]        AS evidence
ORDER BY hops ASC,
         CASE r.sensitivity WHEN 'regulated' THEN 0 ELSE 1 END,
         resource ASC;
