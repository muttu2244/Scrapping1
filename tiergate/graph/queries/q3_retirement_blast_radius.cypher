// Q3 - Retirement blast radius for an array.

MATCH (a:Array {id: $arrayId})<-[:ON_ARRAY]-(:Pool)<-[:MEMBER_OF]-(v:Volume)
MATCH (w:Workload)-[:CONSUMES]->(v)
MATCH (w)-[:SUPPORTS]->(:Application)-[:SUPPORTS]->(bs:BusinessService)
RETURN bs.name AS service, bs.criticality, bs.sla_latency_ms AS strictest_sla_ms,
       collect(DISTINCT w.name) AS workloads,
       collect(DISTINCT v.name) AS volumes
ORDER BY strictest_sla_ms;
