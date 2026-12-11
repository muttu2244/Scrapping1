"""Human confirmation queue for uncertain extractions.

The rule every normaliser follows: ambiguity goes to ``uncertain``, never to a
guess. This module is where a human (or a reviewer agent) clears that queue.

Design
------
* ``Queue`` collects every ``Uncertain`` entry from a batch of extractions,
  tagged with the identity and grant it came from.
* ``decide(item, approved, note)`` records a decision. Approved entries are
  promoted to a concrete grant with the reviewer's note as evidence suffix;
  rejected entries are dropped and recorded as rejected.
* ``apply(graph)`` writes the approved grants into a ``Graph`` as new edges
  (each carrying the original evidence plus ``#confirmed-by:...``), so the audit
  trail shows who decided what.
* Nothing here is automatic. A queue with zero decisions is a valid, useful
  state: it means "the model was not sure, and nobody has ruled yet", which is
  exactly what an auditor wants to see.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .contract import Extraction
from .model import Graph


@dataclass
class QueueItem:
    identity_id: str
    identity_name: str
    field: str
    reason: str
    proposed: dict | None = None  # the grant/value the normaliser proposed, if any
    decided: str | None = None  # "approved" | "rejected" | None
    decided_at: str | None = None
    reviewer: str | None = None
    note: str | None = None

    def to_dict(self) -> dict:
        return {
            "identity_id": self.identity_id,
            "identity_name": self.identity_name,
            "field": self.field,
            "reason": self.reason,
            "proposed": self.proposed,
            "decided": self.decided,
            "decided_at": self.decided_at,
            "reviewer": self.reviewer,
            "note": self.note,
        }


@dataclass
class Queue:
    items: list[QueueItem] = field(default_factory=list)

    @classmethod
    def from_extractions(cls, extractions: list[Extraction]) -> "Queue":
        q = cls()
        for ext in extractions:
            for u in ext.uncertain:
                q.items.append(
                    QueueItem(
                        identity_id=ext.identity["id"],
                        identity_name=ext.identity["name"],
                        field=u.field,
                        reason=u.reason,
                    )
                )
            # Grants with confidence below the bar also need a human.
            for grant in ext.grants:
                if grant.confidence < 0.9:
                    q.items.append(
                        QueueItem(
                            identity_id=ext.identity["id"],
                            identity_name=ext.identity["name"],
                            field=f"grant:{grant.role}->{grant.resource}",
                            reason=f"low confidence ({grant.confidence:.2f}) on {grant.actions}",
                            proposed=grant.to_dict(),
                        )
                    )
        return q

    def pending(self) -> list[QueueItem]:
        return [i for i in self.items if i.decided is None]

    def decided_items(self) -> list[QueueItem]:
        return [i for i in self.items if i.decided is not None]

    def decide(self, index: int, approved: bool, reviewer: str, note: str = "") -> QueueItem:
        if index < 0 or index >= len(self.items):
            raise IndexError(f"queue index {index} out of range")
        item = self.items[index]
        if item.decided is not None:
            raise ValueError(f"item {index} already decided: {item.decided}")
        item.decided = "approved" if approved else "rejected"
        item.decided_at = datetime.now(timezone.utc).isoformat()
        item.reviewer = reviewer
        item.note = note
        return item

    def decide_by_identity(self, identity_id: str, approved: bool, reviewer: str, note: str = "") -> list[QueueItem]:
        touched = []
        for i, item in enumerate(self.items):
            if item.identity_id == identity_id and item.decided is None:
                self.decide(i, approved, reviewer, note)
                touched.append(item)
        return touched

    def summary(self) -> dict:
        return {
            "total": len(self.items),
            "pending": len(self.pending()),
            "approved": sum(1 for i in self.items if i.decided == "approved"),
            "rejected": sum(1 for i in self.items if i.decided == "rejected"),
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps([i.to_dict() for i in self.items], indent=indent)

    @classmethod
    def from_json(cls, text: str) -> "Queue":
        q = cls()
        for raw in json.loads(text):
            q.items.append(
                QueueItem(
                    identity_id=raw["identity_id"],
                    identity_name=raw["identity_name"],
                    field=raw["field"],
                    reason=raw["reason"],
                    proposed=raw.get("proposed"),
                    decided=raw.get("decided"),
                    decided_at=raw.get("decided_at"),
                    reviewer=raw.get("reviewer"),
                    note=raw.get("note"),
                )
            )
        return q

    def save(self, path: str | Path) -> None:
        Path(path).write_text(self.to_json(), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "Queue":
        return cls.from_json(Path(path).read_text(encoding="utf-8"))

    def apply(self, graph: Graph) -> int:
        """Write approved grants into the graph as new edges. Returns count."""
        written = 0
        for item in self.items:
            if item.decided != "approved":
                continue
            if not item.proposed:
                continue
            grant = item.proposed
            ident_id = grant.get("identity_id") or item.identity_id
            if not graph.has(ident_id):
                continue
            # Approved grants become HAS_ROLE edges; the evidence records the
            # reviewer so the audit trail survives a challenge.
            role_id = f"role-confirmed-{grant['role']}"
            if not graph.has(role_id):
                graph.add_node(
                    role_id,
                    ["Role"],
                    name=grant["role"],
                    actions=grant["actions"],
                    resource_scope="*" if grant.get("wildcard") else "confirmed",
                    synthetic=False,
                    evidence=f"confirmed by {item.reviewer}",
                )
            evidence = f"{grant['evidence']}#confirmed-by:{item.reviewer}"
            if item.note:
                evidence = f"{evidence}:{item.note}"
            graph.add_edge(ident_id, "HAS_ROLE", role_id, evidence)
            written += 1
        return written
