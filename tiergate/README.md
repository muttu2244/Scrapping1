# Tiergate — Storage Placement & Data-Dependency Intelligence

Week 1 scaffold: synthetic storage estate with planted defects, evidence-enforcing
graph, six questions answered locally, no cloud, no database, no API key.

## Run

```bash
python tiergate/scripts/gen_estate.py      # build estate + exports
python tiergate/scripts/load_estate.py     # validate + write Neo4j load
python tiergate/scripts/run_queries.py     # run Q1-Q6
bash tiergate/scripts/smoke_test.sh       # end-to-end, 15 checks
python -m pytest tiergate/tests -q         # unit tests
```

## What it answers

- **Q1** Dark data — volumes with no consumer.
- **Q2** Mis-tiered data — cold on expensive, hot on cheap.
- **Q3** Retirement blast radius — business services depending on an array.
- **Q4** Undocumented consumers of candidate volumes.
- **Q5** Hot path from a volume to a business service.
- **Q6** Protection and retention drift.

## Estate

3 arrays, 6 pools, 200 volumes, 3 sites, 12+3 workloads, 50 snapshots, 30 days of
telemetry. Planted defects: 20 cold-on-tier0, 6 hot-on-archive, 1 EOL array,
3 undocumented quarterly consumers, 2 pools replicating to their own site, 20 dark
volumes.

## Evidence rule

Every relationship carries an `evidence` field citing a file and line/path.
`add_edge` raises `EvidenceError` if it is missing. The smoke test asserts
zero edges without evidence.

## Status

Week 1 complete (zero credits). Weeks 2-6 (BigQuery telemetry, Token Factory
consumer extraction, plan builder, findings depth, hardening) pending, plus
AuraDB verification and hosting — see `pendingTasksForSecurityProject.pdf`.
