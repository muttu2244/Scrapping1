// Q4 — Shortest escalation path to a crown jewel.
//
// The demo's path proof. `shortestPath` over an undirected-free pattern with a
// hop cap: short enough to be believable, long enough to be honest.
//
// Parameter: $identityId

MATCH (start:Identity {id: $identityId}), (jewel:Resource {sensitivity: 'regulated'})
MATCH p = shortestPath(
        (start)-[:HAS_ROLE|CAN_ASSUME|CAN_CALL|HOLDS|GRANTS|ON*1..6]->(jewel))
RETURN jewel.name                                     AS target,
       length(p)                                      AS hops,
       [n IN nodes(p) | coalesce(n.name, n.id)]        AS path,
       [rel IN relationships(p) | rel.evidence]        AS evidence
ORDER BY hops ASC, target ASC;
