// Q2 - Mis-tiered data in both directions.

MATCH (v:Volume)
WHERE (v.tier = 'tier0' AND v.iops_p95 < 10)
   OR (v.tier IN ['tier2', 'archive'] AND v.iops_p95 > 500)
RETURN CASE WHEN v.tier = 'tier0' AND v.iops_p95 < 10 THEN 'cold_on_expensive'
            ELSE 'hot_on_cheap' END AS finding,
       v.name, v.tier, v.iops_p95, v.size_gb
ORDER BY finding, v.size_gb DESC;
