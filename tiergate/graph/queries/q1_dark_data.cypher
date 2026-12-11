// Q1 - Dark data: volumes with no consumer at all.

MATCH (v:Volume)
WHERE NOT EXISTS { MATCH (:Workload)-[:CONSUMES]->(v) }
  AND (v.is_dark = true
       OR v.last_accessed IS NULL
       OR date(v.last_accessed) < date() - duration({days: 180}))
RETURN v.name, v.size_gb, v.tier, v.iops_p95, v.last_accessed, v.sensitivity
ORDER BY v.size_gb DESC;
