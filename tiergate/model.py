"""Graph primitives for Tiergate.

Same discipline as Ghostkey: no edge without file-level evidence, one id space,
labels are additive so a node can be both :Volume and :Snapshot target etc.
"""

from __future__ import annotations

from dataclasses import dataclass, field

REL_TYPES = frozenset(
    {
        "CONSUMES",
        "SUPPORTS",
        "MEMBER_OF",
        "ON_ARRAY",
        "LOCATED_IN",
        "SNAPSHOT_OF",
        "REPLICATES_TO",
        "GOVERNS",
        "OWNS",
    }
)

REACH_RELS = ("CONSUMES", "SUPPORTS", "MEMBER_OF", "ON_ARRAY", "LOCATED_IN",
               "SNAPSHOT_OF", "REPLICATES_TO", "GOVERNS")


class EvidenceError(ValueError):
    pass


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
        return {"src": self.src, "rel": self.rel, "dst": self.dst,
                "evidence": self.evidence, "props": self.props}


class Graph:
    def __init__(self) -> None:
        self._nodes: dict[str, Node] = {}
        self._out: dict[str, list[Edge]] = {}
        self._in: dict[str, list[Edge]] = {}
        self.edges: list[Edge] = []

    def add_node(self, node_id, labels, **props) -> Node:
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

    def node(self, node_id):
        try:
            return self._nodes[node_id]
        except KeyError:
            raise KeyError(f"unknown node id: {node_id!r}") from None

    def has(self, node_id):
        return node_id in self._nodes

    @property
    def nodes(self):
        return list(self._nodes.values())

    def by_label(self, label):
        return [n for n in self._nodes.values() if label in n.labels]

    def add_edge(self, src, rel, dst, evidence, **props):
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

    def out(self, node_id, rel=None):
        edges = self._out.get(node_id, [])
        if rel is None:
            return list(edges)
        return [e for e in edges if e.rel == rel]

    def inn(self, node_id, rel=None):
        edges = self._in.get(node_id, [])
        if rel is None:
            return list(edges)
        return [e for e in edges if e.rel == rel]

    def counts(self):
        labels = {}
        rels = {}
        for n in self._nodes.values():
            for label in n.labels:
                labels[label] = labels.get(label, 0) + 1
        for e in self.edges:
            rels[e.rel] = rels.get(e.rel, 0) + 1
        return {"nodes": len(self._nodes), "edges": len(self.edges),
                "by_label": dict(sorted(labels.items())),
                "by_rel": dict(sorted(rels.items()))}

    def to_dict(self):
        return {"nodes": [n.to_dict() for n in self._nodes.values()],
                "edges": [e.to_dict() for e in self.edges]}
