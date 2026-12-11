"""Graph primitives for Ghostkey.

Two rules live here, in code, rather than in a style guide:

1. **No edge without evidence.** ``Graph.add_edge`` raises ``EvidenceError`` if a
   relationship would exist without a file-level citation. A finding that cannot
   survive "where did you see that?" is not a finding, it is a rumour.
2. **One id space.** Ids are unique across the whole graph, so a node may carry
   several labels — an AI agent is both ``:Identity`` and ``:Agent`` — exactly as
   it does in Neo4j.
"""

from __future__ import annotations

from dataclasses import dataclass, field

REL_TYPES = frozenset(
    {
        "HAS_ROLE",
        "GRANTS",
        "ON",
        "CAN_ASSUME",
        "CAN_CALL",
        "HOLDS",
        "OWNS",
        "ENCRYPTED_WITH",
        "USES_TOKEN_FROM",
    }
)

#: The relationship types a compromise can travel along. Used by Q1/Q4/Q5.
REACH_RELS = ("HAS_ROLE", "GRANTS", "ON", "CAN_ASSUME", "CAN_CALL", "HOLDS")


class EvidenceError(ValueError):
    """An edge was about to exist without a citation. This is never allowed."""


@dataclass
class Node:
    id: str
    labels: tuple[str, ...]
    props: dict

    def get(self, key, default=None):
        return self.props.get(key, default)

    @property
    def label(self) -> str:
        return self.labels[0]

    @property
    def name(self) -> str:
        return self.props.get("name") or self.id

    def to_dict(self) -> dict:
        return {"id": self.id, "labels": list(self.labels), "props": self.props}


@dataclass(frozen=True)
class Edge:
    src: str
    rel: str
    dst: str
    evidence: str
    props: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "src": self.src,
            "rel": self.rel,
            "dst": self.dst,
            "evidence": self.evidence,
            "props": self.props,
        }


class Graph:
    """A small directed multigraph with evidence enforcement."""

    def __init__(self) -> None:
        self._nodes: dict[str, Node] = {}
        self._out: dict[str, list[Edge]] = {}
        self._in: dict[str, list[Edge]] = {}
        self.edges: list[Edge] = []

    # -- nodes -------------------------------------------------------------
    def add_node(self, node_id: str, labels, **props) -> Node:
        if isinstance(labels, str):
            labels = [labels]
        labels = tuple(labels)
        existing = self._nodes.get(node_id)
        if existing is not None:
            merged = tuple(dict.fromkeys(existing.labels + labels))
            existing.labels = merged
            existing.props.update(props)
            return existing
        node = Node(node_id, tuple(dict.fromkeys(labels)), dict(props))
        if not node.props.get("name"):
            node.props["name"] = node_id
        self._nodes[node_id] = node
        self._out[node_id] = []
        self._in[node_id] = []
        return node

    def node(self, node_id: str) -> Node:
        try:
            return self._nodes[node_id]
        except KeyError:
            raise KeyError(f"unknown node id: {node_id!r}") from None

    def has(self, node_id: str) -> bool:
        return node_id in self._nodes

    @property
    def nodes(self) -> list[Node]:
        return list(self._nodes.values())

    def by_label(self, label: str) -> list[Node]:
        return [n for n in self._nodes.values() if label in n.labels]

    # -- edges -------------------------------------------------------------
    def add_edge(self, src: str, rel: str, dst: str, evidence: str, **props) -> Edge:
        if rel not in REL_TYPES:
            raise ValueError(f"{rel!r} is not a declared relationship type")
        if not isinstance(evidence, str) or not evidence.strip():
            raise EvidenceError(f"{src} -[{rel}]-> {dst} has no evidence citation")
        if src not in self._nodes:
            raise KeyError(f"edge source not in graph: {src!r}")
        if dst not in self._nodes:
            raise KeyError(f"edge target not in graph: {dst!r}")
        edge = Edge(src, rel, dst, evidence.strip(), dict(props))
        self.edges.append(edge)
        self._out[src].append(edge)
        self._in[dst].append(edge)
        return edge

    def out(self, node_id: str, rel: str | None = None) -> list[Edge]:
        edges = self._out.get(node_id, [])
        if rel is None:
            return list(edges)
        return [e for e in edges if e.rel == rel]

    def inn(self, node_id: str, rel: str | None = None) -> list[Edge]:
        edges = self._in.get(node_id, [])
        if rel is None:
            return list(edges)
        return [e for e in edges if e.rel == rel]

    # -- reporting ---------------------------------------------------------
    def counts(self) -> dict:
        labels: dict[str, int] = {}
        rels: dict[str, int] = {}
        for n in self._nodes.values():
            for label in n.labels:
                labels[label] = labels.get(label, 0) + 1
        for e in self.edges:
            rels[e.rel] = rels.get(e.rel, 0) + 1
        return {
            "nodes": len(self._nodes),
            "edges": len(self.edges),
            "by_label": dict(sorted(labels.items())),
            "by_rel": dict(sorted(rels.items())),
        }

    def to_dict(self) -> dict:
        return {
            "nodes": [n.to_dict() for n in self._nodes.values()],
            "edges": [e.to_dict() for e in self.edges],
        }
