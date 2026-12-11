#!/usr/bin/env python
"""Validate the Tiergate estate and write the Neo4j load.

    python tiergate/scripts/load_estate.py
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tiergate"))

from tiergate import estate, neo4j_load  # noqa: E402
from tiergate.model import EvidenceError  # noqa: E402


def validate(graph):
    missing = [e for e in graph.edges if not (e.evidence or "").strip()]
    if missing:
        raise EvidenceError(f"{len(missing)} relationship(s) have no evidence")
    dangling = [e for e in graph.edges if not graph.has(e.src) or not graph.has(e.dst)]
    if dangling:
        raise ValueError(f"{len(dangling)} relationship(s) point at missing nodes")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--neo4j", action="store_true")
    args = parser.parse_args()

    g, _, _ = estate.build()
    validate(g)

    out = Path(__file__).resolve().parents[1] / "data" / "load.cypher"
    path = neo4j_load.write_cypher(g, out)
    counts = g.counts()
    print(f"validated {counts['edges']} edges, all with evidence")
    print(f"wrote     {path} ({len(neo4j_load.statements(g))} statements)")

    if args.neo4j:
        env = neo4j_load.from_env()
        if not env["uri"] or not env["password"]:
            print("NEO4J_URI / NEO4J_PASSWORD not set")
            return 2
        ran = neo4j_load.push(g, env["uri"], env["user"], env["password"], env["database"])
        print(f"pushed    {ran} statements")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
