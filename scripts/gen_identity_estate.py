#!/usr/bin/env python
"""Generate the synthetic identity estate and its answer key.

    python scripts/gen_identity_estate.py

Writes ``data/estate.json`` (the whole graph, for inspection) and
``docs/ground_truth.json`` (the planted chains and expected findings).
Deterministic: same seed, same output, every time.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ghostkey import estate  # noqa: E402


def main() -> int:
    graph, truth = estate.build()

    data_dir = Path("data")
    data_dir.mkdir(exist_ok=True)
    (data_dir / "estate.json").write_text(
        json.dumps(graph.to_dict(), indent=2), encoding="utf-8"
    )

    docs = Path("docs")
    docs.mkdir(exist_ok=True)
    (docs / "ground_truth.json").write_text(
        json.dumps(truth, indent=2), encoding="utf-8"
    )

    counts = graph.counts()
    labels = counts["by_label"]
    print(
        f"estate: {labels.get('Identity', 0)} identities | "
        f"{labels.get('Agent', 0)} agents | "
        f"{labels.get('Role', 0)} roles | "
        f"{labels.get('Resource', 0)} resources | "
        f"{labels.get('Tool', 0)} tools"
    )
    print(f"edges:  {counts['edges']}")
    print(f"wrote:  data/estate.json, docs/ground_truth.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
