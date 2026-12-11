// Q6 - Protection and retention drift.

MATCH (v:Volume)<-[:SNAPSHOT_OF]-(s:Snapshot)
WHERE s.immutable = false
   OR (v.sensitivity IN ['pii', 'regulated']
       AND duration.between(date(s.taken_at), date()).days > $retentionDays)
OPTIONAL MATCH (v)-[:MEMBER_OF]->(p:Pool)-[:REPLICATES_TO]->(p2:Pool)-[:ON_ARRAY]->(a2:Array)-[:LOCATED_IN]->(site2:Site)
MATCH (v)-[:MEMBER_OF]->(:Pool)-[:ON_ARRAY]->(:Array)-[:LOCATED_IN]->(src:Site)
RETURN v.name, v.sensitivity, s.immutable,
       duration.between(date(s.taken_at), date()).days AS snapshot_age_days,
       src.name AS primary_site,
       CASE WHEN site2 = src THEN 'same-site (BAD)' ELSE coalesce(site2.name, 'none') END AS replica_site
ORDER BY v.sensitivity DESC, snapshot_age_days DESC;
