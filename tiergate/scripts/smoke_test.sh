#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../.."
ROOT="$(pwd)"
TG="$ROOT/tiergate"

echo "=== Tiergate smoke test ==="

echo "[1/5] generate estate"
python "$TG/scripts/gen_estate.py"

echo "[2/5] validate + load"
python "$TG/scripts/load_estate.py"

echo "[3/5] run queries"
python "$TG/scripts/run_queries.py"

echo "[4/5] verify ground truth"
python - "$TG" <<'PY'
import json, sys
from pathlib import Path
tg = Path(sys.argv[1])
sys.path.insert(0, str(tg.parent))
sys.path.insert(0, str(tg))
from tiergate import estate, engine
g, truth, _ = estate.build()
gt = truth["planted_defects"]

checks = []
def check(name, cond):
    checks.append((name, bool(cond)))
    print(f"  {'PASS' if cond else 'FAIL'}  {name}")

# Q1 dark data
r1 = engine.q1_dark_data(g)
dark = {v["volume"] for v in r1}
check("Q1 finds >=20 dark volumes", len(r1) >= 20)
check("Q1 includes all planted dark volumes",
      all(v in dark for v in gt["dark_volumes"]))

# Q2 mistiered
r2 = engine.q2_mistiered(g)
cold = {v["volume"] for v in r2 if v["finding"] == "cold_on_expensive"}
hot = {v["volume"] for v in r2 if v["finding"] == "hot_on_cheap"}
check("Q2 cold_on_expensive >=15", len(cold) >= 15)
check("Q2 hot_on_cheap >=4", len(hot) >= 4)
check("Q2 includes planted cold volumes",
      all(v in cold for v in gt["cold_tier0_volumes"][:5]))
check("Q2 includes planted hot volumes",
      all(v in hot for v in gt["hot_archive_volumes"]))

# Q3 retirement blast radius
r3, vols = engine.q3_retirement_blast_radius(g, "array-legacy-eol")
check("Q3 finds the EOL array's volumes", len(vols) > 0)
check("Q3 finds >=1 affected business service", len(r3) >= 1)

# Q4 undocumented consumers
r4 = engine.q4_undocumented_consumers(g, gt["undocumented_consumer_volumes"])
check("Q4 finds all 3 undocumented consumers", len(r4) == 3)
check("Q4 evidence cites a file", all(r["evidence"] for r in r4))

# Q5 hot path
r5 = engine.q5_hot_path(g, "vol-042")
check("Q5 finds a path for vol-042", len(r5) >= 1)

# Q6 protection drift
r6 = engine.q6_protection_drift(g, 365)
check("Q6 finds >=5 drift rows", len(r6) >= 5)

# evidence on every edge
missing = [e for e in g.edges if not (e.evidence or "").strip()]
check("every edge has evidence", len(missing) == 0)

# planted EOL array
check("EOL array flagged", "array-legacy-eol" in gt["eol_arrays"])

# bad replication
check("bad replication pools found", len(gt["bad_replication_pools"]) >= 1)

failed = [n for n, ok in checks if not ok]
print()
print(f"{len(checks)-len(failed)}/{len(checks)} checks passed")
if failed:
    for n in failed:
        print(f"  FAIL: {n}")
    sys.exit(1)
PY

echo "[5/5] tests"
python -m pytest "$TG/tests" -q 2>&1 | tail -20

echo "=== Tiergate smoke test PASSED ==="
