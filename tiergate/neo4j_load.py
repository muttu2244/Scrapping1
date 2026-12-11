"""Load the Tiergate estate into Neo4j with idempotent MERGE statements.

Identical in behaviour to ghostkey/neo4j_load.py; duplicated so Tiergate stays
self-contained.
"""

from __future__ import annotations

import os
from pathlib import Path

from .model import Graph

DEFAULT_OUT = Path("data/load.cypher")


def _quote(text):
    return "'" + str(text).replace("\\", "\\\\").replace("'", "\\'") + "'"


def _value(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(_value(v) for v in value) + "]"
    return _quote(value)


def _map(props):
    if not props:
        return "{}"
    parts = [f"{key}: {_value(val)}" for key, val in props.items()]
    return "{" + ", ".join(parts) + "}"


def statements(g):
    out = []
    for node in g.nodes:
        labels = ":".join(f"`{label}`" for label in node.labels)
        out.append(f"MERGE (n:{labels} {{id: {_quote(node.id)}}}) SET n += {_map(node.props)};")
    for edge in g.edges:
        src_labels = ":".join(f"`{l}`" for l in g.node(edge.src).labels[:1])
        dst_labels = ":".join(f"`{l}`" for l in g.node(edge.dst).labels[:1])
        props = dict(edge.props)
        props["evidence"] = edge.evidence
        out.append(
            "MATCH (a:{src} {{id: {aid}}}), (b:{dst} {{id: {bid}}}) "
            "MERGE (a)-[r:`{rel}`]->(b) SET r += {props};".format(
                src=src_labels, dst=dst_labels, aid=_quote(edge.src),
                bid=_quote(edge.dst), rel=edge.rel, props=_map(props)))
    return out


def write_cypher(g, path=DEFAULT_OUT):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    body = "\n".join(statements(g))
    header = ("// Tiergate - generated graph load.\n"
              "// Idempotent: safe to re-run. Every relationship carries `evidence`.\n"
              "// Run schema.cypher first.\n\n")
    target.write_text(header + body + "\n", encoding="utf-8")
    return target


def push(g, uri, user, password, database="neo4j"):
    try:
        from neo4j import GraphDatabase
    except ImportError as exc:
        raise SystemExit("neo4j driver not installed; run data/load.cypher by hand") from exc
    batch = statements(g)
    driver = GraphDatabase.driver(uri, auth=(user, password))
    try:
        with driver.session(database=database) as session:
            for statement in batch:
                session.run(statement)
    finally:
        driver.close()
    return len(batch)


def from_env():
    return {"uri": os.environ.get("NEO4J_URI", ""),
            "user": os.environ.get("NEO4J_USER", "neo4j"),
            "password": os.environ.get("NEO4J_PASSWORD", ""),
            "database": os.environ.get("NEO4J_DATABASE", "neo4j")}
