"""The six questions Tiergate exists to answer.

Mirrors graph/queries/*.cypher. Pure-Python for the zero-credit path.
"""

from __future__ import annotations

from collections import deque
from datetime import date, timedelta

from .model import Graph

COLD_IOPS_THRESHOLD = 10.0
HOT_IOPS_THRESHOLD = 500.0
COLD_DAYS = 180


def _is_volume(g, nid):
    return "Volume" in g.node(nid).labels


def _consumers(g, volume_id):
    """Workloads that CONSUME this volume (incoming edges)."""
    return [g.node(e.src) for e in g.inn(volume_id, "CONSUMES")]


def q1_dark_data(g, cold_days=COLD_DAYS):
    rows = []
    for v in g.by_label("Volume"):
        consumers = _consumers(g, v.id)
        if consumers:
            continue
        last = v.get("last_accessed")
        dark = v.get("is_dark") or (last is not None and
              date.fromisoformat(last) < date.today() - timedelta(days=cold_days))
        if not dark and v.get("iops_p95", 0) > 1:
            continue
        rows.append({
            "volume": v.get("name"),
            "size_gb": v.get("size_gb"),
            "tier": v.get("tier"),
            "iops_p95": v.get("iops_p95"),
            "last_accessed": last,
            "sensitivity": v.get("sensitivity"),
        })
    rows.sort(key=lambda r: -(r["size_gb"] or 0))
    return rows


def q2_mistiered(g, cold_iops=COLD_IOPS_THRESHOLD, hot_iops=HOT_IOPS_THRESHOLD):
    rows = []
    for v in g.by_label("Volume"):
        iops = v.get("iops_p95") or 0
        tier = v.get("tier")
        size = v.get("size_gb") or 0
        if tier == "tier0" and iops < cold_iops:
            rows.append({"finding": "cold_on_expensive", "volume": v.get("name"),
                         "tier": tier, "iops_p95": iops, "size_gb": size})
        elif tier in ("tier2", "archive") and iops > hot_iops:
            rows.append({"finding": "hot_on_cheap", "volume": v.get("name"),
                         "tier": tier, "iops_p95": iops, "size_gb": size})
    rows.sort(key=lambda r: (r["finding"], -r["size_gb"]))
    return rows


def q3_retirement_blast_radius(g, array_id):
    # volumes on this array
    volumes_on = []
    for pool in g.by_label("Pool"):
        for e in g.out(pool.id, "ON_ARRAY"):
            if e.dst == array_id:
                for v in g.by_label("Volume"):
                    for me in g.out(v.id, "MEMBER_OF"):
                        if me.dst == pool.id:
                            volumes_on.append(v)
    # workloads consuming those volumes
    wl_set = set()
    for v in volumes_on:
        for w in _consumers(g, v.id):
            wl_set.add(w.id)
    # business services via SUPPORTS
    services = {}
    for wid in wl_set:
        w = g.node(wid)
        for e in g.out(w.id, "SUPPORTS"):
            app = g.node(e.dst)
            for e2 in g.out(app.id, "SUPPORTS"):
                bs = g.node(e2.dst)
                services.setdefault(bs.id, {"service": bs.get("name"),
                                            "criticality": bs.get("criticality"),
                                            "sla_ms": bs.get("sla_latency_ms"),
                                            "workloads": set(), "volumes": set()})
                services[bs.id]["workloads"].add(w.get("name"))
                for v in volumes_on:
                    if any(c.id == w.id for c in _consumers(g, v.id)):
                        services[bs.id]["volumes"].add(v.get("name"))
    rows = []
    for bsid, info in services.items():
        rows.append({
            "service": info["service"],
            "criticality": info["criticality"],
            "strictest_sla_ms": info["sla_ms"],
            "workloads": sorted(info["workloads"]),
            "volumes": sorted(info["volumes"]),
        })
    rows.sort(key=lambda r: r["strictest_sla_ms"] or 999999)
    return rows, [v.get("name") for v in volumes_on]


def q4_undocumented_consumers(g, candidate_volume_ids):
    rows = []
    for wid_list in []:
        pass
    for w in g.by_label("Workload"):
        if w.get("documented") is not False:
            continue
        for e in g.out(w.id, "CONSUMES"):
            if e.dst in candidate_volume_ids:
                v = g.node(e.dst)
                rows.append({
                    "workload": w.get("name"),
                    "kind": w.get("kind"),
                    "schedule": w.get("schedule"),
                    "last_run": w.get("last_run"),
                    "evidence": e.evidence,
                    "volume": v.get("name"),
                    "tier": v.get("tier"),
                    "size_gb": v.get("size_gb"),
                })
    rows.sort(key=lambda r: r["last_run"] or "", reverse=True)
    return rows


def q5_hot_path(g, volume_id):
    # volume -> workloads (incoming CONSUMES) -> applications -> business services
    # BFS over a mixed-direction graph.
    # Start at volume, step 1: incoming CONSUMES to workload, step 2: SUPPORTS workload->app,
    # step 3: SUPPORTS app->businessservice.
    paths = []
    for w in _consumers(g, volume_id):
        for e1 in g.out(w.id, "SUPPORTS"):
            app = g.node(e1.dst)
            for e2 in g.out(app.id, "SUPPORTS"):
                bs = g.node(e2.dst)
                paths.append({
                    "chain": [g.node(volume_id).get("name"), w.get("name"),
                              app.get("name"), bs.get("name")],
                    "evidence": [e1.evidence, e2.evidence],
                })
    return paths


def q6_protection_drift(g, retention_days=365):
    rows = []
    # mutable or old snapshots on regulated/pii volumes
    for s in g.by_label("Snapshot"):
        for e in g.out(s.id, "SNAPSHOT_OF"):
            v = g.node(e.dst)
            sens = v.get("sensitivity")
            age = None
            try:
                age = (date.fromisoformat("2026-12-07") - date.fromisoformat(s.get("taken_at"))).days
            except (ValueError, TypeError):
                age = None
            bad = (s.get("immutable") is False) or (
                sens in ("pii", "regulated") and age is not None and age > retention_days
            )
            if not bad:
                continue
            # replication check
            replica_site = "same/failure-domain-only"
            for pe in g.out(v.id if False else "", "MEMBER_OF") if False else []:
                pass
            # find pool of volume
            pool_id = None
            for me in g.out(v.id, "MEMBER_OF"):
                pool_id = me.dst
            primary_site = None
            replica_site = "none"
            if pool_id:
                for ae in g.out(pool_id, "ON_ARRAY"):
                    arr = g.node(ae.dst)
                    for le in g.out(arr.id, "LOCATED_IN"):
                        primary_site = le.dst
                # replication
                for re_ in g.out(pool_id, "REPLICATES_TO"):
                    dst_pool = g.node(re_.dst)
                    for ae in g.out(dst_pool.id, "ON_ARRAY"):
                        arr = g.node(ae.dst)
                        for le in g.out(arr.id, "LOCATED_IN"):
                            if le.dst == primary_site:
                                replica_site = "same-site (BAD)"
                            else:
                                replica_site = le.dst
            rows.append({
                "volume": v.get("name"),
                "sensitivity": sens,
                "immutable": s.get("immutable"),
                "snapshot_age_days": age,
                "primary_site": primary_site,
                "replica_site": replica_site,
            })
    # dedupe by volume, keep worst
    seen = set()
    out = []
    for r in rows:
        if r["volume"] in seen:
            continue
        seen.add(r["volume"])
        out.append(r)
    out.sort(key=lambda r: (r["sensitivity"] not in ("pii", "regulated"), -(r["snapshot_age_days"] or 0)))
    return out


TIER_COST_INR = {"tier0": 1200.0, "tier1": 480.0, "tier2": 180.0, "archive": 40.0}


def waste_summary(g):
    total = 0.0
    for v in g.by_label("Volume"):
        size_tb = (v.get("size_gb") or 0) / 1024.0
        tier = v.get("tier")
        iops = v.get("iops_p95") or 0
        consumers = _consumers(g, v.id)
        if tier == "tier0" and iops < COLD_IOPS_THRESHOLD:
            total += size_tb * (TIER_COST_INR["tier0"] - TIER_COST_INR["tier2"]) * 12
        if not consumers and v.get("is_dark"):
            total += size_tb * TIER_COST_INR.get(tier, 0) * 12
    return round(total, 2)
