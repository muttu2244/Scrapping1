"""A deterministic synthetic storage estate for Tiergate.

Everything is invented: arrays, pools, volumes, telemetry, job configs. The planted
defects are the point - they are what the six queries must find, and they are
recorded in docs/ground_truth.json so the smoke test is a real test.
"""

from __future__ import annotations

import random
from datetime import date, timedelta

from .model import Graph

SEED = 1337
AS_OF = date(2026, 12, 7)

SITES = ["site-primary", "site-dr", "site-branch"]
SITE_REGION = {"site-primary": "us-east-1", "site-dr": "us-west-2",
               "site-branch": "eu-west-1"}

ARRAYS = [
    ("array-flash", "FlashArray-X", "3.2.1", None, "site-primary"),
    ("array-hybrid", "HybridArray-H", "2.8.4", None, "site-primary"),
    ("array-legacy-eol", "LegacyArray-L", "1.4.0", "2025-06-30", "site-dr"),
]

POOLS = [
    ("pool-flash-0", "array-flash", "raid6", 48.0),
    ("pool-flash-1", "array-flash", "raid6", 48.0),
    ("pool-hybrid-0", "array-hybrid", "raid5", 96.0),
    ("pool-hybrid-1", "array-hybrid", "raid5", 96.0),
    ("pool-legacy-0", "array-legacy-eol", "raid10", 24.0),
    ("pool-legacy-1", "array-legacy-eol", "raid10", 24.0),
]

TIERS = ["tier0", "tier1", "tier2", "archive"]
TIER_COST = {"tier0": 1200.0, "tier1": 480.0, "tier2": 180.0, "archive": 40.0}  # Rs per TB per month

SENSITIVITIES = ["public", "internal", "pii", "regulated"]

VOLUME_COUNT = 200

WORKLOADS = [
    ("wl-etl-finance", "etl-finance", "etl", "nightly", "2026-12-06", "batch", True),
    ("wl-etl-hr", "etl-hr", "etl", "nightly", "2026-12-06", "batch", True),
    ("wl-etl-sales", "etl-sales", "etl", "nightly", "2026-12-05", "batch", True),
    ("wl-report-fin", "report-finance", "report", "weekly", "2026-12-01", "statutory", True),
    ("wl-report-ops", "report-ops", "report", "weekly", "2026-11-28", "internal", True),
    ("wl-report-exec", "report-exec", "report", "monthly", "2026-11-15", "internal", True),
    ("wl-batch-recon", "batch-recon", "batch", "nightly", "2026-12-06", "batch", True),
    ("wl-batch-archive", "batch-archive", "batch", "weekly", "2026-12-02", "batch", True),
    ("wl-api-orders", "api-orders", "api", "continuous", "2026-12-07", "interactive", True),
    ("wl-api-search", "api-search", "api", "continuous", "2026-12-07", "interactive", True),
    ("wl-backup-nightly", "backup-nightly", "backup", "nightly", "2026-12-06", "backup", True),
    ("wl-backup-weekly", "backup-weekly", "backup", "weekly", "2026-12-03", "backup", True),
]

# 3 undocumented quarterly consumers (planted)
UNDOCUMENTED = [
    ("wl-reg-report-q", "reg-report-q", "report", "quarterly", "2026-09-10", "statutory", False),
    ("wl-audit-extract", "audit-extract", "report", "quarterly", "2026-08-22", "statutory", False),
    ("wl-tax-recon", "tax-recon", "batch", "quarterly", "2026-09-30", "statutory", False),
]

APPLICATIONS = [
    ("app-finance", "finance-suite", "tier1", "prod"),
    ("app-ops", "ops-portal", "tier2", "prod"),
    ("app-analytics", "analytics-hub", "tier2", "prod"),
]

BUSINESS_SERVICES = [
    ("bs-finance-close", "financial-close", "finance-lead", "critical", 200),
    ("bs-reg-reporting", "regulatory-reporting", "compliance-lead", "critical", 500),
    ("bs-ops-dashboard", "operations-dashboard", "ops-lead", "high", 1000),
]

POLICIES = [
    ("pol-retention-7y", "retention-7y", 2555, "tier2"),
    ("pol-retention-1y", "retention-1y", 365, "archive"),
    ("pol-regulated", "regulated-data", 3650, "tier0"),
]

# planted defects
COLD_TIER0_COUNT = 20
HOT_ARCHIVE_COUNT = 6
UNDOC_CONSUMER_VOLUMES = ["vol-042", "vol-117", "vol-183"]


def _telemetry_for(volume_id, profile, rng):
    """30 daily rows for one volume."""
    rows = []
    base_date = AS_OF - timedelta(days=30)
    for d in range(30):
        day = base_date + timedelta(days=d)
        if profile == "cold":
            iops = rng.uniform(0.1, 4.0)
        elif profile == "hot":
            iops = rng.uniform(600, 2500)
        elif profile == "dark":
            iops = 0.0
        elif profile == "normal":
            iops = rng.uniform(20, 200)
        else:
            iops = rng.uniform(5, 50)
        rows.append({
            "collected_at": day.isoformat(),
            "volume_id": volume_id,
            "tier": None,  # filled later from volume
            "iops_read": round(iops * 0.7, 2),
            "iops_write": round(iops * 0.3, 2),
            "mbps": round(iops * 0.05, 2),
            "latency_ms_p95": round(rng.uniform(2, 8) if profile != "hot" else rng.uniform(0.5, 2.0), 2),
            "queue_depth": round(rng.uniform(0, 2), 2),
            "capacity_used_gb": None,
            "snapshot_count": rng.randint(0, 3),
        })
    return rows


def build():
    rng = random.Random(SEED)
    g = Graph()
    telemetry = {}

    # --- sites ---
    for sid in SITES:
        g.add_node(sid, ["Site"], name=sid, region=SITE_REGION[sid],
                   evidence=f"inventory/sites.csv#{sid}")

    # --- arrays ---
    for aid, model, fw, eol, site in ARRAYS:
        g.add_node(aid, ["Array"], name=aid, model=model, firmware=fw,
                   eol_date=eol, site=site,
                   evidence=f"inventory/arrays.csv#{aid}")
        g.add_edge(aid, "LOCATED_IN", site, f"inventory/arrays.csv#{aid}.site")

    # --- pools ---
    for pid, array, raid, usable in POOLS:
        g.add_node(pid, ["Pool"], name=pid, raid=raid, usable_tb=usable,
                   evidence=f"inventory/pools.csv#{pid}")
        g.add_edge(pid, "ON_ARRAY", array, f"inventory/pools.csv#{pid}.array")

    # --- volumes ---
    # Decide which volumes are cold-tier0, hot-archive, dark, normal
    cold_tier0 = set(f"vol-{i:03d}" for i in rng.sample(range(VOLUME_COUNT), COLD_TIER0_COUNT))
    hot_archive = set(f"vol-{i:03d}" for i in rng.sample(
        [i for i in range(VOLUME_COUNT) if f"vol-{i:03d}" not in cold_tier0],
        HOT_ARCHIVE_COUNT))
    dark_candidates = [i for i in range(VOLUME_COUNT) if f"vol-{i:03d}" not in UNDOC_CONSUMER_VOLUMES]
    dark = set(f"vol-{i:03d}" for i in rng.sample(dark_candidates, 20))

    # assign pools round-robin-ish with randomness
    pool_ids = [p[0] for p in POOLS]
    for i in range(VOLUME_COUNT):
        vid = f"vol-{i:03d}"
        pool = pool_ids[i % len(pool_ids)]
        # tier
        if vid in cold_tier0:
            tier = "tier0"
            profile = "cold"
        elif vid in hot_archive:
            tier = "archive"
            profile = "hot"
        elif vid in dark:
            tier = "tier2"
            profile = "dark"
        else:
            tier = rng.choice(TIERS)
            profile = "normal" if rng.random() > 0.15 else "medium"
        size_gb = rng.choice([50, 100, 250, 500, 1000, 2000])
        sensitivity = rng.choice(SENSITIVITIES)
        if vid in UNDOC_CONSUMER_VOLUMES:
            sensitivity = "regulated"
        is_dark = vid in dark
        last_accessed = (AS_OF - timedelta(days=rng.randint(400, 600))).isoformat() if is_dark \
            else (AS_OF - timedelta(days=rng.randint(0, 60))).isoformat()
        g.add_node(vid, ["Volume"], name=vid, size_gb=size_gb, tier=tier,
                   sensitivity=sensitivity, is_dark=is_dark, last_accessed=last_accessed,
                   iops_p95=0.0, read_ratio=0.0, evidence=f"inventory/volumes.csv#{vid}")
        g.add_edge(vid, "MEMBER_OF", pool, f"inventory/volumes.csv#{vid}.pool")
        telemetry[vid] = _telemetry_for(vid, profile, rng)
        # fill tier + capacity in telemetry rows
        for row in telemetry[vid]:
            row["tier"] = tier
            row["capacity_used_gb"] = round(size_gb * rng.uniform(0.3, 0.9), 2)

    # compute hotness and write back to volume props
    for vid in [f"vol-{i:03d}" for i in range(VOLUME_COUNT)]:
        rows = telemetry[vid]
        iops_list = [r["iops_read"] + r["iops_write"] for r in rows]
        iops_list_sorted = sorted(iops_list)
        p95 = iops_list_sorted[int(0.95 * (len(iops_list_sorted) - 1))]
        total_read = sum(r["iops_read"] for r in rows)
        total_all = sum(r["iops_read"] + r["iops_write"] for r in rows) or 1
        read_ratio = round(total_read / total_all, 3)
        last_seen = max(r["collected_at"] for r in rows)
        g.node(vid).props["iops_p95"] = round(p95, 2)
        g.node(vid).props["read_ratio"] = read_ratio
        g.node(vid).props["last_seen"] = last_seen

    # --- workloads ---
    all_workloads = list(WORKLOADS) + list(UNDOCUMENTED)
    for wid, name, kind, schedule, last_run, sla_class, documented in all_workloads:
        g.add_node(wid, ["Workload"], name=name, kind=kind, schedule=schedule,
                   last_run=last_run, sla_class=sla_class, documented=documented,
                   evidence=f"inventory/workloads.csv#{wid}")

    # --- applications ---
    for aid, name, tier, env in APPLICATIONS:
        g.add_node(aid, ["Application"], name=name, tier=tier, env=env,
                   evidence=f"inventory/applications.csv#{aid}")

    # --- business services ---
    for bsid, name, owner, crit, sla in BUSINESS_SERVICES:
        g.add_node(bsid, ["BusinessService"], name=name, owner=owner,
                   criticality=crit, sla_latency_ms=sla,
                   evidence=f"inventory/business_services.csv#{bsid}")

    # --- snapshots ---
    snap_count = 50
    for i in range(snap_count):
        sid = f"snap-{i:03d}"
        vid = f"vol-{rng.randrange(VOLUME_COUNT):03d}"
        taken = AS_OF - timedelta(days=rng.randint(0, 120))
        immutable = rng.random() > 0.3
        # planted: some regulated volumes have old mutable snapshots
        vol_sens = g.node(vid).get("sensitivity")
        if vol_sens in ("pii", "regulated") and rng.random() < 0.4:
            immutable = False
            taken = AS_OF - timedelta(days=rng.randint(200, 400))
        g.add_node(sid, ["Snapshot"], name=sid, taken_at=taken.isoformat(),
                   size_gb=rng.choice([10, 50, 100]), immutable=immutable,
                   evidence=f"inventory/snapshots.csv#{sid}")
        g.add_edge(sid, "SNAPSHOT_OF", vid, f"inventory/snapshots.csv#{sid}.volume")

    # --- policies ---
    for pid, name, retention, tier_rule in POLICIES:
        g.add_node(pid, ["Policy"], name=name, retention_days=retention,
                   tier_rule=tier_rule, evidence=f"inventory/policies.csv#{pid}")
    # governs: regulated policy governs regulated volumes; retention-7y governs pii
    for i in range(VOLUME_COUNT):
        vid = f"vol-{i:03d}"
        sens = g.node(vid).get("sensitivity")
        if sens in ("pii", "regulated"):
            g.add_edge("pol-regulated", "GOVERNS", vid, f"inventory/policies.csv#pol-regulated.governs")
        if rng.random() < 0.3:
            g.add_edge("pol-retention-7y", "GOVERNS", vid, f"inventory/policies.csv#pol-retention-7y.governs")

    # --- CONSUMES edges ---
    # documented workloads consume random volumes
    rng2 = random.Random(SEED + 1)
    documented_wls = [w[0] for w in WORKLOADS]
    all_volumes = [f"vol-{i:03d}" for i in range(VOLUME_COUNT) if f"vol-{i:03d}" not in dark]
    for wid in documented_wls:
        for _ in range(rng2.randint(3, 8)):
            vid = rng2.choice(all_volumes)
            mode = rng2.choice(["read", "write", "rw"])
            share = round(rng2.uniform(0.01, 0.3), 3)
            g.add_edge(wid, "CONSUMES", vid,
                       f"inventory/workloads.csv#{wid}.consumes",
                       mode=mode, share=share, confidence=1.0, documented=True)

    # 3 undocumented quarterly consumers consume the planted volumes
    for wid, name, kind, schedule, last_run, sla_class, documented in UNDOCUMENTED:
        vid = UNDOC_CONSUMER_VOLUMES[UNDOCUMENTED.index((wid, name, kind, schedule, last_run, sla_class, documented))]
        g.add_edge(wid, "CONSUMES", vid,
                   f"jobs/{name.replace('-', '_')}.cfg#L14",
                   mode="read", share=0.02, confidence=0.88, documented=False)

    # --- SUPPORTS: workload -> application -> business service ---
    # map workloads to applications
    wl_app_map = {
        "wl-etl-finance": "app-finance", "wl-report-fin": "app-finance",
        "wl-report-ops": "app-ops", "wl-api-orders": "app-ops",
        "wl-api-search": "app-analytics", "wl-etl-sales": "app-analytics",
    }
    for wid, app in wl_app_map.items():
        g.add_edge(wid, "SUPPORTS", app, f"inventory/workloads.csv#{wid}.supports")
    # remaining workloads support app-ops
    for wid, *_ in all_workloads:
        if wid not in wl_app_map:
            g.add_edge(wid, "SUPPORTS", "app-ops", f"inventory/workloads.csv#{wid}.supports")
    g.add_edge("app-finance", "SUPPORTS", "bs-finance-close", "inventory/applications.csv#app-finance.supports")
    g.add_edge("app-ops", "SUPPORTS", "bs-ops-dashboard", "inventory/applications.csv#app-ops.supports")
    g.add_edge("app-analytics", "SUPPORTS", "bs-reg-reporting", "inventory/applications.csv#app-analytics.supports")

    # --- REPLICATES_TO: 2 pools replicate to their own site (planted defect) ---
    # pool-legacy-0 -> pool-legacy-1 (same array/site, bad)
    g.add_edge("pool-legacy-0", "REPLICATES_TO", "pool-legacy-1",
               "inventory/replication.csv#pool-legacy-0", mode="sync", lag=0)
    # pool-hybrid-0 -> pool-flash-0 (cross-site-ish, ok) but also a bad one:
    g.add_edge("pool-hybrid-1", "REPLICATES_TO", "pool-hybrid-0",
               "inventory/replication.csv#pool-hybrid-1", mode="async", lag=30)
    # pool-flash-0 -> pool-hybrid-0 (cross array, ok)
    g.add_edge("pool-flash-0", "REPLICATES_TO", "pool-hybrid-0",
               "inventory/replication.csv#pool-flash-0", mode="async", lag=15)

    # --- OWNS ---
    for bsid, name, owner, crit, sla in BUSINESS_SERVICES:
        # owner is a string label; create a pseudo-team node
        team_id = f"team-{owner}"
        if not g.has(team_id):
            g.add_node(team_id, ["Team"], name=owner, evidence=f"scim/groups.csv#{owner}")
        g.add_edge(bsid, "OWNS", team_id, f"inventory/business_services.csv#{bsid}.owner")

    truth = _ground_truth(g, telemetry)
    return g, truth, telemetry


def _ground_truth(g, telemetry):
    cold_vols = [f"vol-{i:03d}" for i in range(VOLUME_COUNT)
                 if g.node(f"vol-{i:03d}").get("tier") == "tier0"
                 and g.node(f"vol-{i:03d}").get("iops_p95", 0) < 10]
    # planted cold count ~20
    hot_arch = [f"vol-{i:03d}" for i in range(VOLUME_COUNT)
                if g.node(f"vol-{i:03d}").get("tier") == "archive"
                and g.node(f"vol-{i:03d}").get("iops_p95", 0) > 500]
    dark_vols = [f"vol-{i:03d}" for i in range(VOLUME_COUNT)
                 if g.node(f"vol-{i:03d}").get("is_dark")]
    eol_arrays = [a[0] for a in ARRAYS if a[3] is not None and a[3] < "2026-01-01"]
    # volumes on eol array
    eol_volumes = []
    for v in g.by_label("Volume"):
        for e in g.out(v.id, "MEMBER_OF"):
            pool = g.node(e.dst)
            for e2 in g.out(pool.id, "ON_ARRAY"):
                if e2.dst in eol_arrays:
                    eol_volumes.append(v.get("name"))
    # undocumented consumers
    undoc_wls = [w[0] for w in UNDOCUMENTED]
    # pools replicating to same site
    bad_repl = []
    for e in g.edges:
        if e.rel == "REPLICATES_TO":
            # check if src pool and dst pool are on same array/site
            src_pool = g.node(e.src)
            dst_pool = g.node(e.dst)
            src_site = None
            dst_site = None
            for e2 in g.out(src_pool.id if hasattr(src_pool, "id") else e.src, "ON_ARRAY"):
                arr = g.node(e2.dst)
                for e3 in g.out(arr.id, "LOCATED_IN"):
                    src_site = e3.dst
            for e2 in g.out(dst_pool.id if hasattr(dst_pool, "id") else e.dst, "ON_ARRAY"):
                arr = g.node(e2.dst)
                for e3 in g.out(arr.id, "LOCATED_IN"):
                    dst_site = e3.dst
            if src_site and src_site == dst_site:
                bad_repl.append(e.src)

    counts = g.counts()
    return {
        "contract_version": "1.0",
        "generated_by": "tiergate.estate",
        "seed": SEED,
        "as_of": AS_OF.isoformat(),
        "estate": {
            "sites": len(SITES),
            "arrays": len(ARRAYS),
            "pools": len(POOLS),
            "volumes": VOLUME_COUNT,
            "workloads": len(all_workloads) if False else len(WORKLOADS) + len(UNDOCUMENTED),
            "applications": len(APPLICATIONS),
            "business_services": len(BUSINESS_SERVICES),
            "snapshots": 50,
            "policies": len(POLICIES),
            "edges": counts["edges"],
            "by_rel": counts["by_rel"],
            "by_label": counts["by_label"],
            "telemetry_rows": sum(len(v) for v in telemetry.values()),
        },
        "planted_defects": {
            "cold_tier0_volumes": sorted(cold_vols),
            "hot_archive_volumes": sorted(hot_arch),
            "dark_volumes": sorted(dark_vols),
            "eol_arrays": eol_arrays,
            "eol_volumes": sorted(set(eol_volumes)),
            "undocumented_consumer_workloads": undoc_wls,
            "undocumented_consumer_volumes": UNDOC_CONSUMER_VOLUMES,
            "bad_replication_pools": sorted(set(bad_repl)),
        },
        "expected_findings": {
            "q1_dark_data_min": 20,
            "q2_cold_on_expensive_min": 15,
            "q2_hot_on_cheap_min": 4,
            "q3_retirement_blast_radius_array": "array-legacy-eol",
            "q4_undocumented_consumers": 3,
            "q6_protection_drift_min": 5,
        },
        "metrics": {
            "waste_identified_target_inr": 3100000,
            "blocker_precision_target": "100%",
            "blocker_recall_target": "12/12",
            "plan_safety_target": "0 SLA breaches",
        },
        "invariants": {
            "evidence_on_every_edge": True,
        },
    }
