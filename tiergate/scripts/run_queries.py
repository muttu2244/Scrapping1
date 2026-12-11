#!/usr/bin/env python
"""Run the six Tiergate queries against the in-memory estate and print results.

    python tiergate/scripts/run_queries.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tiergate"))

from tiergate import estate, engine  # noqa: E402


def main():
    g, truth, _ = estate.build()
    gt = truth["planted_defects"]

    print("=" * 72)
    print("Q1  Dark data (volumes with no consumer)")
    print("=" * 72)
    r1 = engine.q1_dark_data(g)
    print(f"  {len(r1)} volumes, {sum(x['size_gb'] for x in r1)/1024:.1f} TB")
    for row in r1[:8]:
        print(f"  {row['volume']}  {row['size_gb']:>6} GB  {row['tier']:<8} last={row['last_accessed']}")

    print()
    print("=" * 72)
    print("Q2  Mis-tiered data")
    print("=" * 72)
    r2 = engine.q2_mistiered(g)
    from collections import Counter
    print("  " + "  ".join(f"{k}={v}" for k, v in sorted(Counter(x["finding"] for x in r2).items())))
    for row in r2[:8]:
        print(f"  {row['finding']:<20} {row['volume']}  {row['tier']:<8} iops_p95={row['iops_p95']}")

    print()
    print("=" * 72)
    print("Q3  Retirement blast radius: array-legacy-eol")
    print("=" * 72)
    r3, vols = engine.q3_retirement_blast_radius(g, "array-legacy-eol")
    print(f"  volumes on array: {len(vols)} | business services affected: {len(r3)}")
    for row in r3:
        print(f"  {row['service']:<24} {row['criticality']:<9} sla={row['strictest_sla_ms']}ms "
              f"workloads={len(row['workloads'])}")

    print()
    print("=" * 72)
    print("Q4  Undocumented consumers of candidate volumes")
    print("=" * 72)
    r4 = engine.q4_undocumented_consumers(g, gt["undocumented_consumer_volumes"])
    print(f"  {len(r4)} undocumented consumers")
    for row in r4:
        print(f"  {row['workload']:<18} {row['schedule']:<10} last_run={row['last_run']} "
              f"-> {row['volume']}  ({row['evidence']})")

    print()
    print("=" * 72)
    print("Q5  Hot path to a business service (vol-042)")
    print("=" * 72)
    r5 = engine.q5_hot_path(g, "vol-042")
    for p in r5:
        print("  " + " -> ".join(p["chain"]))

    print()
    print("=" * 72)
    print("Q6  Protection and retention drift")
    print("=" * 72)
    r6 = engine.q6_protection_drift(g, 365)
    print(f"  {len(r6)} volumes with protection/retention issues")
    for row in r6[:10]:
        print(f"  {row['volume']:<10} sens={row['sensitivity']:<10} imm={str(row['immutable']):<5} "
              f"age={row['snapshot_age_days']}  repl={row['replica_site']}")

    print()
    print(f"Waste summary: Rs {engine.waste_summary(g):,.0f}/yr")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
