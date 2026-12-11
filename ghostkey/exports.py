"""Emit the same estate in the three export dialects a real audit receives.

Real exports are inconsistent, so this module is deliberately inconsistent too:

* ``gcp-bindings.json``  — IAM policy bindings, role strings, member arrays
* ``aws-policies.json``  — policy documents with Action/Resource arrays
* ``agents.yaml``        — hand-maintained agent manifests
* ``broken-export.json`` — a truncated file, because real ones arrive truncated

Week 2 feeds these through the normaliser (Nebius Token Factory) and checks that
every one of them lands on the same contract. Week 1 only proves they parse,
and that the malformed one does not.
"""

from __future__ import annotations

import json
from pathlib import Path

from .model import Graph

EXPORT_DIR = Path("data/exports")


def _scalar(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return "null"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value)
    if text == "" or any(c in text for c in ":#{}[],&*?|<>=!%@`'\"\n"):
        return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return text


def _yaml(obj, indent: int = 0) -> str:
    pad = "  " * indent
    lines: list[str] = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            if isinstance(value, (dict, list)) and value:
                lines.append(f"{pad}{key}:")
                lines.append(_yaml(value, indent + 1))
            elif isinstance(value, (dict, list)):
                lines.append(f"{pad}{key}: {'{}' if isinstance(value, dict) else '[]'}")
            else:
                lines.append(f"{pad}{key}: {_scalar(value)}")
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, dict) and item:
                body = _yaml(item, indent + 1).splitlines()
                lines.append(f"{pad}- {body[0].lstrip()}")
                lines.extend(body[1:])
            elif isinstance(item, list):
                lines.append(f"{pad}-")
                lines.append(_yaml(item, indent + 1))
            else:
                lines.append(f"{pad}- {_scalar(item)}")
    return "\n".join(lines)


def gcp_bindings(g: Graph) -> dict:
    """GCP-style: ``bindings: [{role, members: [serviceAccount:...]}]``."""
    role_members: dict[str, list[str]] = {}
    resources: dict[str, list[dict]] = {}
    for edge in g.edges:
        if edge.rel != "HAS_ROLE":
            continue
        role = g.node(edge.dst)
        identity = g.node(edge.src)
        member = {
            "service_account": f"serviceAccount:{identity.name}@demo.iam.gserviceaccount.com",
            "agent": f"principal://agents/{identity.name}",
            "api_key": f"apiKey:{identity.name}",
            "ci_token": f"ciToken:{identity.name}",
            "oauth_app": f"oauth:{identity.name}",
            "human": f"user:{identity.name}@example.com",
        }.get(identity.get("kind"), f"principal:{identity.name}")
        role_members.setdefault(role.get("name"), []).append(member)
        for grant in g.out(role.id, "GRANTS"):
            perm = g.node(grant.dst)
            for on in g.out(perm.id, "ON"):
                target = g.node(on.dst).name
                resources.setdefault(target, []).append(
                    {
                        "role": f"projects/demo/roles/{role.get('name')}",
                        "permission": perm.get("action"),
                        "wildcard": bool(perm.get("wildcard")),
                        "member": member,
                        "evidence": perm.get("evidence"),
                    }
                )
    return {
        "kind": "gcp-iam-export",
        "exported_at": "2026-12-07T09:00:00Z",
        "project": "projects/demo",
        "bindings": [
            {"role": f"projects/demo/roles/{name}", "members": sorted(set(members))}
            for name, members in sorted(role_members.items())
        ],
        "resource_bindings": dict(sorted(resources.items())),
    }


def aws_policies(g: Graph) -> dict:
    """AWS-style: policy documents with Action/Resource arrays."""
    policies = []
    for role in g.by_label("Role"):
        actions, resources = set(), set()
        for grant in g.out(role.id, "GRANTS"):
            perm = g.node(grant.dst)
            actions.add(perm.get("action"))
            for on in g.out(perm.id, "ON"):
                resources.add(g.node(on.dst).name)
        policies.append(
            {
                "PolicyName": role.get("name"),
                "PolicyDocument": {
                    "Version": "2012-10-17",
                    "Statement": [
                        {
                            "Effect": "Allow",
                            "Action": sorted(a for a in actions if a),
                            "Resource": [f"arn:aws:demo:::resource/{r}" for r in sorted(resources)],
                            "Condition": {"StringEquals": {"aws:RequestedRegion": "ap-south-1"}},
                        }
                    ],
                },
                "_evidence": role.get("evidence"),
            }
        )
    attachments = [
        {"Principal": g.node(e.src).name, "PolicyName": g.node(e.dst).get("name"), "_evidence": e.evidence}
        for e in g.edges
        if e.rel == "HAS_ROLE"
    ]
    return {
        "kind": "aws-iam-export",
        "exported_at": "2026-12-07T09:00:00Z",
        "account": "123456789012",
        "policies": policies,
        "attachments": attachments,
    }


def agent_manifests(g: Graph) -> list[dict]:
    """YAML manifests: the format nobody validates and everybody edits by hand."""
    manifests = []
    for agent in g.by_label("Agent"):
        tools = []
        for call in g.out(agent.id, "CAN_CALL"):
            tool = g.node(call.dst)
            holders = [g.node(e.dst).name for e in g.out(tool.id, "HOLDS")]
            tools.append(
                {
                    "name": tool.get("name"),
                    "mcp": bool(tool.get("mcp")),
                    "holds_identity": holders[0] if holders else None,
                    "manifest": tool.get("manifest"),
                }
            )
        manifests.append(
            {
                "id": agent.name,
                "name": agent.get("name"),
                "model": agent.get("model"),
                "framework": agent.get("framework"),
                "autonomy": agent.get("autonomy"),
                "trusted_input": bool(agent.get("trusted_input")),
                "inputs": list(agent.get("inputs") or []),
                "tools": tools,
            }
        )
    return sorted(manifests, key=lambda m: m["id"])


def write_all(g: Graph, out_dir: Path | str = EXPORT_DIR) -> dict[str, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written: dict[str, Path] = {}

    path = out / "gcp-bindings.json"
    path.write_text(json.dumps(gcp_bindings(g), indent=2), encoding="utf-8")
    written["gcp"] = path

    path = out / "aws-policies.json"
    path.write_text(json.dumps(aws_policies(g), indent=2), encoding="utf-8")
    written["aws"] = path

    path = out / "agents.yaml"
    path.write_text(_yaml({"agents": agent_manifests(g)}) + "\n", encoding="utf-8")
    written["agents"] = path

    # Deliberately malformed: truncated mid-object, as if the export was
    # interrupted. The normaliser must reject this rather than guess.
    path = out / "broken-export.json"
    path.write_text(
        '{\n  "bindings": [\n    {"role": "roles/cloudsql.client", "members": ["serviceAccount:sa-su',
        encoding="utf-8",
    )
    written["broken"] = path

    return written
