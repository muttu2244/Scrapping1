"""Emit the storage estate in the export dialects a real audit receives.

Inventory CSVs, a 30-day telemetry CSV, job configs (the consumer-extraction
input) and a runbook. All deterministic from the seeded estate.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path

from . import estate

EXPORT_DIR = Path("data/exports")


def _write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def write_all(g, truth, telemetry, out_dir=EXPORT_DIR) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written = {}

    inv = out / "inventory"
    inv.mkdir(exist_ok=True)

    # sites
    _write_csv(inv / "sites.csv", ["site_id", "region"],
               [[s, estate.SITE_REGION[s]] for s in estate.SITES])
    written["sites"] = inv / "sites.csv"

    # arrays
    _write_csv(inv / "arrays.csv", ["array_id", "model", "firmware", "eol_date", "site"],
               [[a[0], a[1], a[2], a[3] or "", a[4]] for a in estate.ARRAYS])
    written["arrays"] = inv / "arrays.csv"

    # pools
    _write_csv(inv / "pools.csv", ["pool_id", "array_id", "raid", "usable_tb"],
               [[p[0], p[1], p[2], p[3]] for p in estate.POOLS])
    written["pools"] = inv / "pools.csv"

    # volumes
    vol_rows = []
    for v in g.by_label("Volume"):
        vol_rows.append([
            v.get("name"), v.get("size_gb"), v.get("tier"), v.get("sensitivity"),
            v.get("is_dark"), v.get("last_accessed"), v.get("iops_p95"),
            v.get("read_ratio"), v.get("last_seen"),
        ])
    _write_csv(inv / "volumes.csv",
               ["volume_id", "size_gb", "tier", "sensitivity", "is_dark",
                "last_accessed", "iops_p95", "read_ratio", "last_seen"],
               vol_rows)
    written["volumes"] = inv / "volumes.csv"

    # workloads
    wl_rows = []
    for w in g.by_label("Workload"):
        wl_rows.append([w.get("name"), w.get("kind"), w.get("schedule"),
                        w.get("last_run"), w.get("sla_class"), w.get("documented")])
    _write_csv(inv / "workloads.csv",
               ["workload_id", "kind", "schedule", "last_run", "sla_class", "documented"],
               wl_rows)
    written["workloads"] = inv / "workloads.csv"

    # applications
    _write_csv(inv / "applications.csv", ["app_id", "name", "tier", "env"],
               [[a[0], a[1], a[2], a[3]] for a in estate.APPLICATIONS])
    written["applications"] = inv / "applications.csv"

    # business services
    _write_csv(inv / "business_services.csv", ["bs_id", "name", "owner", "criticality", "sla_latency_ms"],
               [[b[0], b[1], b[2], b[3], b[4]] for b in estate.BUSINESS_SERVICES])
    written["business_services"] = inv / "business_services.csv"

    # snapshots
    snap_rows = []
    for s in g.by_label("Snapshot"):
        snap_rows.append([s.get("name"), s.get("taken_at"), s.get("size_gb"), s.get("immutable")])
    _write_csv(inv / "snapshots.csv", ["snapshot_id", "taken_at", "size_gb", "immutable"], snap_rows)
    written["snapshots"] = inv / "snapshots.csv"

    # policies
    _write_csv(inv / "policies.csv", ["policy_id", "name", "retention_days", "tier_rule"],
               [[p[0], p[1], p[2], p[3]] for p in estate.POLICIES])
    written["policies"] = inv / "policies.csv"

    # replication
    repl_rows = []
    for e in g.edges:
        if e.rel == "REPLICATES_TO":
            repl_rows.append([e.src, e.dst, e.props.get("mode"), e.props.get("lag"), e.evidence])
    _write_csv(inv / "replication.csv", ["src_pool", "dst_pool", "mode", "lag", "evidence"], repl_rows)
    written["replication"] = inv / "replication.csv"

    # CONSUMES edges (the documented ones) as a CSV for transparency
    cons_rows = []
    for e in g.edges:
        if e.rel == "CONSUMES":
            cons_rows.append([e.src, e.dst, e.props.get("mode"), e.props.get("share"),
                             e.props.get("confidence"), e.props.get("documented"), e.evidence])
    _write_csv(inv / "consumes.csv",
               ["workload_id", "volume_id", "mode", "share", "confidence", "documented", "evidence"],
               cons_rows)
    written["consumes"] = inv / "consumes.csv"

    # telemetry CSV (all volumes, 30 days)
    tel_dir = out / "telemetry"
    tel_dir.mkdir(exist_ok=True)
    tel_path = tel_dir / "telemetry.csv"
    with tel_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["collected_at", "volume_id", "tier", "iops_read", "iops_write",
                    "mbps", "latency_ms_p95", "queue_depth", "capacity_used_gb", "snapshot_count"])
        for vid, rows in telemetry.items():
            for r in rows:
                w.writerow([r["collected_at"], r["volume_id"], r["tier"], r["iops_read"],
                            r["iops_write"], r["mbps"], r["latency_ms_p95"], r["queue_depth"],
                            r["capacity_used_gb"], r["snapshot_count"]])
    written["telemetry"] = tel_path

    # job configs (consumer extraction inputs) - 6 files
    jobs_dir = out / "jobs"
    jobs_dir.mkdir(exist_ok=True)
    job_configs = [
        ("reg_report_q.cfg", "reg-report-q", "vol-042",
         "# reg_report_q.cfg - quarterly regulatory report\n"
         "INPUT_PATH=/mnt/legacy/fin-07\n"
         "SCHEDULE=quarterly\n"
         "OWNER=finance-team\n"
         "SLA=statutory\n"),
        ("audit_extract.cfg", "audit-extract", "vol-117",
         "# audit_extract.cfg\n"
         "SOURCE=/shares/archive/audit-07\n"
         "SCHEDULE=quarterly\n"
         "OWNER=compliance\n"
         "SLA=statutory\n"),
        ("tax_recon.cfg", "tax-recon", "vol-183",
         "# tax_recon.sh\n"
         "mount=/mnt/legacy/tax-03\n"
         "cron=0 2 1 */3 *\n"
         "OWNER=finance-team\n"),
        ("etl_finance.cfg", "etl-finance", None,
         "# etl_finance.cfg\nINPUT=/mnt/primary/fin-data\nSCHEDULE=nightly\n"),
        ("backup_nightly.cfg", "backup-nightly", None,
         "# backup_nightly.cfg\nSRC=/mnt/primary/*\nSCHEDULE=nightly\nRETENTION=30d\n"),
        ("report_ops.cfg", "report-ops", None,
         "# report_ops.cfg\nINPUT=/mnt/primary/ops-metrics\nSCHEDULE=weekly\n"),
    ]
    for fname, wl, vol, content in job_configs:
        p = jobs_dir / fname
        p.write_text(content, encoding="utf-8")
        written.setdefault("jobs", []).append(p)

    # runbook
    runbook = out / "runbooks" / "storage-runbook.md"
    runbook.parent.mkdir(exist_ok=True)
    runbook.write_text(
        "# Storage runbook\n\n"
        "The finance extractor reads vol-legacy-fin-07 (mounted at /mnt/legacy/fin-07).\n"
        "Schedule: quarterly. SLA: statutory reporting, 5 business days.\n"
        "Owner: finance-team. Last successful run: 2026-09-10.\n\n"
        "Note: this volume is NOT in the CMDB application inventory. It was found\n"
        "by reading this runbook. Do not archive without confirming with finance.\n",
        encoding="utf-8",
    )
    written["runbook"] = runbook

    # malformed export (for the normaliser test)
    (out / "broken-export.json").write_text('{"bindings": [{"role": "x", "members": ["u', encoding="utf-8")

    return written
