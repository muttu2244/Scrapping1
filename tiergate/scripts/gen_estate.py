#!/usr/bin/env python
"""Generate the Tiergate synthetic storage estate.

    python tiergate/scripts/gen_estate.py   (run from project root)

Writes tiergate/data/estate.json, tiergate/docs/ground_truth.json,
and the export files under tiergate/data/exports/.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tiergate"))

from tiergate import estate, exports, engine  # noqa: E402


def main():
    g, truth, telemetry = estate.build()

    data_dir = Path(__file__).resolve().parents[1] / "data"
    data_dir.mkdir(exist_ok=True)
    (data_dir / "estate.json").write_text(json.dumps(g.to_dict(), indent=2), encoding="utf-8")

    # store telemetry separately (large)
    (data_dir / "telemetry.json").write_text(json.dumps(telemetry, indent=1), encoding="utf-8")

    docs = Path(__file__).resolve().parents[1] / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "ground_truth.json").write_text(json.dumps(truth, indent=2), encoding="utf-8")

    exports.write_all(g, truth, telemetry, data_dir / "exports")

    counts = g.counts()
    labels = counts["by_label"]
    print(f"estate: {labels.get('Volume',0)} volumes | {labels.get('Workload',0)} workloads | "
          f"{labels.get('Array',0)} arrays | {labels.get('Pool',0)} pools | "
          f"{labels.get('Site',0)} sites | {labels.get('Snapshot',0)} snapshots")
    print(f"edges:  {counts['edges']}  |  telemetry rows: {truth['estate']['telemetry_rows']}")
    print(f"waste estimate: Rs {engine.waste_summary(g):,.0f}/yr")
    print("wrote:  data/estate.json, data/telemetry.json, docs/ground_truth.json, data/exports/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
