// Q5 - Hot path from a volume to a business service.

MATCH (v:Volume {id: $volumeId})<-[:CONSUMES]-(w:Workload)-[:SUPPORTS]->(a:Application)-[:SUPPORTS]->(bs:BusinessService)
RETURN [v.name, w.name, a.name, bs.name] AS chain;
