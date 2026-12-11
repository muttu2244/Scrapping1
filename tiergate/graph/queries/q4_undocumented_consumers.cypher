// Q4 - Undocumented consumers of candidate volumes.

MATCH (w:Workload {documented: false})-[:CONSUMES]->(v:Volume)
WHERE v.id IN $candidateVolumeIds
RETURN w.name, w.kind, w.schedule, w.last_run, w.evidence,
       v.name, v.tier, v.size_gb
ORDER BY w.last_run DESC;
