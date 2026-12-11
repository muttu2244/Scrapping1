"""The six questions Ghostkey exists to answer.

Each function mirrors a file in ``graph/queries/``. The Cypher files are the
AuraDB path; the Python here is the zero-credit path used by the smoke test. They
must agree, so the semantics are documented once, in one place.

Conventions
-----------
* A "hop" is one edge. An identity reaching a resource through
  ``HAS_ROLE -> GRANTS -> ON`` is 3 hops.
* Reachability is cycle-safe: a node is never visited twice inside one path.
* Q1/Q4/Q5 answer with the **shortest** path per target. Reporting every path is
  noise; reporting the shortest path is what an attacker would use.
"""

from __future__ import annotations

from collections import deque
from datetime import date, timedelta

from .model import REACH_RELS, Graph

CROWN_SENSITIVITIES = ("pii", "regulated")
RISK_WEIGHT = {"regulated": 100, "pii": 60, "internal": 20, "public": 5}


def is_write_action(action: str | None, wildcard: bool = False) -> bool:
    """True for anything that can change or destroy state.

    Catches the bare verbs and the namespaced ones (``db.write``,
    ``bucket.delete``) because real exports use both.
    """
    if wildcard:
        return True
    a = (action or "").strip().lower()
    if a in {"write", "delete", "admin", "*", "owner", "setiampolicy"}:
        return True
    return a.endswith(".write") or a.endswith(".delete") or "admin" in a


# ---------------------------------------------------------------------------
# traversal
# ---------------------------------------------------------------------------
def iter_paths(g: Graph, start: str, rels=REACH_RELS, max_hops: int = 6):
    """Yield every cycle-free path from ``start``, as ``(node_ids, edges)``."""
    stack = [(start, [start], [])]
    while stack:
        current, node_path, edge_path = stack.pop()
        if edge_path:
            yield node_path, edge_path
        if len(edge_path) >= max_hops:
            continue
        for edge in g.out(current):
            if edge.rel not in rels:
                continue
            if edge.dst in node_path:  # cycle guard
                continue
            stack.append((edge.dst, node_path + [edge.dst], edge_path + [edge]))


def shortest_paths(g: Graph, start: str, accept, rels=REACH_RELS, max_hops: int = 6):
    """Breadth-first: ``{target_id: (node_path, edge_path)}``, shortest per target."""
    queue = deque([(start, [start], [])])
    best: dict[str, tuple[list[str], list]] = {}
    while queue:
        current, node_path, edge_path = queue.popleft()
        if edge_path and current not in best and accept(current):
            best[current] = (node_path, edge_path)
        if len(edge_path) >= max_hops:
            continue
        for edge in g.out(current):
            if edge.rel not in rels or edge.dst in node_path:
                continue
            queue.append((edge.dst, node_path + [edge.dst], edge_path + [edge]))
    return best


def _path_names(g: Graph, node_path: list[str]) -> list[str]:
    return [g.node(n).name for n in node_path]


def _evidence(edge_path) -> list[str]:
    return [e.evidence for e in edge_path]


def _is_resource(g: Graph, node_id: str) -> bool:
    return "Resource" in g.node(node_id).labels


def _sensitivity(g: Graph, node_id: str) -> str:
    return g.node(node_id).get("sensitivity") or "internal"


# ---------------------------------------------------------------------------
# Q1 — what can this identity reach, and how far?
# ---------------------------------------------------------------------------
def q1_reach(g: Graph, identity_id: str, max_hops: int = 6) -> list[dict]:
    if not g.has(identity_id):
        raise KeyError(f"unknown identity: {identity_id!r}")

    def accept(nid: str) -> bool:
        return _is_resource(g, nid) and _sensitivity(g, nid) in CROWN_SENSITIVITIES

    found = shortest_paths(g, identity_id, accept, REACH_RELS, max_hops)
    rows = []
    for target, (node_path, edge_path) in found.items():
        rows.append(
            {
                "identity": g.node(identity_id).name,
                "resource": g.node(target).name,
                "kind": g.node(target).get("kind"),
                "sensitivity": _sensitivity(g, target),
                "hops": len(edge_path),
                "path": _path_names(g, node_path),
                "evidence": _evidence(edge_path),
            }
        )
    rows.sort(key=lambda r: (r["hops"], r["sensitivity"] != "regulated", r["resource"]))
    return rows


# ---------------------------------------------------------------------------
# Q2 — prompt-injection exposure: untrusted input that can write
# ---------------------------------------------------------------------------
def _roles_within(g: Graph, starts, max_hops: int = 4) -> dict[str, tuple[list[str], list]]:
    """Roles reachable from any of ``starts`` via HAS_ROLE | CAN_ASSUME."""
    rels = ("HAS_ROLE", "CAN_ASSUME")
    found: dict[str, tuple[list[str], list]] = {}
    queue = deque((s, [s], []) for s in sorted(starts))
    while queue:
        current, node_path, edge_path = queue.popleft()
        if current in found:
            continue
        if edge_path and "Role" in g.node(current).labels:
            found[current] = (node_path, edge_path)
            continue  # a Role does not lead to another Role here
        if len(edge_path) >= max_hops:
            continue
        for edge in g.out(current):
            if edge.rel not in rels or edge.dst in node_path:
                continue
            queue.append((edge.dst, node_path + [edge.dst], edge_path + [edge]))
    return found


def q2_injection(g: Graph, max_role_hops: int = 4) -> list[dict]:
    rows = []
    for agent in g.by_label("Agent"):
        if agent.get("trusted_input") is not False:
            continue
        tools = [g.node(e.dst) for e in g.out(agent.id, "CAN_CALL")]
        holders = set()
        for tool in tools:
            holders |= {e.dst for e in g.out(tool.id, "HOLDS")}
        roles = _roles_within(g, holders, max_role_hops)

        writable, actions = set(), set()
        for role_id in roles:
            for perm in g.out(role_id, "GRANTS"):
                p = g.node(perm.dst)
                if not is_write_action(p.get("action"), bool(p.get("wildcard"))):
                    continue
                actions.add(p.get("action"))
                for on in g.out(p.id, "ON"):
                    writable.add(g.node(on.dst).name)

        if not writable:
            continue
        rows.append(
            {
                "agent": agent.name,
                "untrusted_inputs": agent.get("inputs") or [],
                "tools": sorted(t.name for t in tools),
                "writable_resources": sorted(writable),
                "actions": sorted(a for a in actions if a),
                "write_count": len(writable),
            }
        )
    rows.sort(key=lambda r: (-r["write_count"], r["agent"]))
    return rows


# ---------------------------------------------------------------------------
# Q3 — dormant but privileged
# ---------------------------------------------------------------------------
def q3_dormant(g: Graph, as_of: date, days: int = 90) -> list[dict]:
    cutoff = as_of - timedelta(days=days)
    rows = []
    for ident in g.by_label("Identity"):
        last_used = ident.get("last_used")
        if last_used is not None:
            try:
                if date.fromisoformat(last_used) >= cutoff:
                    continue
            except ValueError:  # unparseable date is itself a finding
                pass
        privileged, sample = set(), []
        for rel in g.out(ident.id, "HAS_ROLE"):
            for grant in g.out(rel.dst, "GRANTS"):
                perm = g.node(grant.dst)
                if not is_write_action(perm.get("action"), bool(perm.get("wildcard"))):
                    continue
                privileged.add(perm.get("action"))
                for on in g.out(perm.id, "ON"):
                    name = g.node(on.dst).name
                    if name not in sample:
                        sample.append(name)
        if not privileged:
            continue
        rows.append(
            {
                "identity": ident.name,
                "kind": ident.get("kind"),
                "last_used": last_used,
                "owner": ident.get("owner") or "UNOWNED",
                "privileged_actions": sorted(a for a in privileged if a),
                "sample_resources": sample[:5],
                "resource_count": len(sample),
            }
        )
    rows.sort(key=lambda r: (-r["resource_count"], r["identity"]))
    return rows


# ---------------------------------------------------------------------------
# Q4 — shortest escalation path to a crown jewel
# ---------------------------------------------------------------------------
def q4_escalation(g: Graph, identity_id: str, max_hops: int = 6) -> list[dict]:
    if not g.has(identity_id):
        raise KeyError(f"unknown identity: {identity_id!r}")

    def accept(nid: str) -> bool:
        return _is_resource(g, nid) and _sensitivity(g, nid) == "regulated"

    found = shortest_paths(g, identity_id, accept, REACH_RELS, max_hops)
    rows = []
    for target, (node_path, edge_path) in found.items():
        rows.append(
            {
                "target": g.node(target).name,
                "hops": len(edge_path),
                "path": _path_names(g, node_path),
                "evidence": _evidence(edge_path),
            }
        )
    rows.sort(key=lambda r: (r["hops"], r["target"]))
    return rows


# ---------------------------------------------------------------------------
# Q5 — blast radius of one compromised identity
# ---------------------------------------------------------------------------
def q5_blast_radius(g: Graph, identity_id: str, max_hops: int = 6) -> dict:
    if not g.has(identity_id):
        raise KeyError(f"unknown identity: {identity_id!r}")

    found = shortest_paths(
        g, identity_id, lambda nid: _is_resource(g, nid), REACH_RELS, max_hops
    )
    by_sensitivity: dict[str, list[str]] = {}
    for target in found:
        by_sensitivity.setdefault(_sensitivity(g, target), []).append(g.node(target).name)

    rows = []
    total = 0
    for sensitivity, names in by_sensitivity.items():
        points = RISK_WEIGHT.get(sensitivity, 5) * len(names)
        total += points
        rows.append(
            {
                "sensitivity": sensitivity,
                "reachable": len(names),
                "risk_points": points,
                "resources": sorted(names),
            }
        )
    rows.sort(key=lambda r: -r["risk_points"])
    return {"identity": g.node(identity_id).name, "risk_score": total, "by_sensitivity": rows}


# ---------------------------------------------------------------------------
# Q6 — wildcard and unowned identities
# ---------------------------------------------------------------------------
def q6_wildcard_unowned(g: Graph) -> list[dict]:
    rows = []
    for ident in g.by_label("Identity"):
        wildcards, actions, scope = [], set(), []
        for binding in g.out(ident.id, "HAS_ROLE"):
            role = g.node(binding.dst)
            role_wildcard = role.get("resource_scope") == "*"
            for grant in g.out(role.id, "GRANTS"):
                perm = g.node(grant.dst)
                if not (perm.get("wildcard") is True or role_wildcard):
                    continue
                wildcards.append(perm.id)
                actions.add(perm.get("action"))
                for on in g.out(perm.id, "ON"):
                    name = g.node(on.dst).name
                    if name not in scope:
                        scope.append(name)
        if not wildcards:
            continue
        owners = [g.node(e.dst).name for e in g.out(ident.id, "OWNS")]
        rows.append(
            {
                "identity": ident.name,
                "kind": ident.get("kind"),
                "last_used": ident.get("last_used"),
                "actions": sorted(a for a in actions if a),
                "scope_sample": scope[:5],
                "scope_count": len(scope),
                "owner": owners[0] if owners else "UNOWNED",
            }
        )
    rows.sort(key=lambda r: (r["owner"] != "UNOWNED", -r["scope_count"], r["identity"]))
    return rows


# ---------------------------------------------------------------------------
# aggregate reporting
# ---------------------------------------------------------------------------
def crown_jewel_reach(g: Graph, max_hops: int = 6) -> list[dict]:
    """Which identities reach which crown jewels — the headline number."""
    rows = []
    for ident in g.by_label("Identity"):
        reach = q1_reach(g, ident.id, max_hops)
        if reach:
            rows.append(
                {
                    "identity": ident.name,
                    "kind": ident.get("kind"),
                    "crown_jewels": len(reach),
                    "min_hops": min(r["hops"] for r in reach),
                }
            )
    rows.sort(key=lambda r: (-r["crown_jewels"], r["min_hops"], r["identity"]))
    return rows
