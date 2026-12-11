#!/usr/bin/env python
"""Validate the estate and write the Neo4j load.

    python scripts/load_graph.py            # validate + write data/load.cypher
    python scripts/load_graph.py --neo4j    # also push to AuraDB (needs .env)

Validation is the point: the loader refuses to continue if any relationship is
missing evidence, or if an edge points at a node that does not exist.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ghostkey import estate, neo4j_load  # noqa: E402
from ghostkey.model import EvidenceError  # noqa: E402


def validate(graph) -> None:
    missing = [e for e in graph.edges if not (e.evidence or "").strip()]
    if missing:
        raise EvidenceError(f"{len(missing)} relationship(s) have no evidence citation")
    dangling = [
        e for e in graph.edges if not graph.has(e.src) or not graph.has(e.dst)
    ]
    if dangling:
        raise ValueError(f"{len(dangling)} relationship(s) point at missing nodes")
    insufficient = [
        e for e in graph.edges if e.rel == "HAS_ROLE" and not e.evidence.startswith("iam/") and not e.evidence.startswith("estate/")
    ]
    if insufficient:
        raise EvidenceError(f"{len(insufficient)} role binding(s) cite a non-IAM source")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--neo4j", action="store_true", help="push to Neo4j after writing")
    args = parser.parse_args()

    graph, _ = estate.build()
    validate(graph)

    path = neo4j_load.write_cypher(graph)
    counts = graph.counts()
    print(f"validated {counts['edges']} edges, all with evidence")
    print(f"wrote     {path} ({len(neo4j_load.statements(graph))} statements)")

    if args.neo4j:
        env = neo4j_load.from_env()
        if not env["uri"] or not env["password"]:
            print("NEO4J_URI / NEO4J_PASSWORD are not set; see .env.example")
            return 2
        ran = neo4j_load.push(graph, env["uri"], env["user"], env["password"], env["database"])
        print(f"pushed    {ran} statements to {env['uri']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
