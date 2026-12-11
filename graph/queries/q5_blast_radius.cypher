// Q5 — Blast radius of one compromised identity.
//
// Impact scoring for the report: how many resources, weighted by sensitivity.
// The weights are a deliberate, documented choice, not a measurement.
//
// Parameter: $identityId

MATCH (i:Identity {id: $identityId})
MATCH (i)-[:HAS_ROLE|CAN_ASSUME|CAN_CALL|HOLDS|GRANTS|ON*1..6]->(r:Resource)
WITH coalesce(r.sensitivity, 'internal') AS sensitivity,
     count(DISTINCT r)                   AS reachable,
     collect(DISTINCT r.name)[0..10]     AS resources
RETURN sensitivity,
       reachable,
       CASE sensitivity WHEN 'regulated' THEN 100
                        WHEN 'pii'       THEN 60
                        WHEN 'internal'  THEN 20
                        ELSE 5 END * reachable AS risk_points,
       resources
ORDER BY risk_points DESC;
