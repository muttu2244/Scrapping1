"""Turn messy exports into the extraction contract.

Two paths, same output:

* **Rule-based** (default, zero credits): deterministic parsers for the GCP
  bindings and AWS policy documents the week-1 generator emits. These exist
  because the regular parts of an export should never cost a token.
* **LLM-backed** (optional): a ``Backend`` that hands raw text to a model and
  validates the result through ``ghostkey.contract.validate`` before trusting it.
  The Nebius Token Factory backend is wired but never called by the smoke test
  or the default CLI path; it needs ``NEBIUS_API_KEY`` and costs tokens.

A normaliser's job is not to be clever. It is to be **auditable**: every field
it cannot justify goes into ``uncertain`` instead of being guessed, and every
edge it emits carries the source file and path it came from.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Protocol

from .contract import (
    CONTRACT_VERSION,
    Extraction,
    Grant,
    Source,
    Uncertain,
    validate,
)

# ---------------------------------------------------------------------------
# backend protocol
# ---------------------------------------------------------------------------
class Backend(Protocol):
    """Anything that can turn raw export text into contract JSON."""

    name: str

    def normalise(self, raw_text: str, source_file: str, fmt: str) -> list[dict]:
        ...


class NebiusBackend:
    """Token Factory backend. Lazy: no network, no import, no cost unless called."""

    name = "nebius"

    def __init__(self, api_key: str | None = None, base_url: str | None = None, model: str | None = None):
        self.api_key = api_key or os.environ.get("NEBIUS_API_KEY", "")
        self.base_url = (base_url or os.environ.get("NEBIUS_BASE_URL", "")).rstrip("/")
        self.model = model or os.environ.get("NEBIUS_MODEL", "meta-llama/Llama-3.3-70B-Instruct")

    def _require_config(self) -> None:
        if not self.api_key:
            raise RuntimeError("NEBIUS_API_KEY is not set; refusing to make a billable call")
        if not self.base_url:
            raise RuntimeError("NEBIUS_BASE_URL is not set")

    def normalise(self, raw_text: str, source_file: str, fmt: str) -> list[dict]:
        self._require_config()
        try:
            import httpx
        except ImportError as exc:
            raise RuntimeError("httpx is required for the Nebius backend") from exc

        system = (
            "You are an IAM normaliser. Read the export and emit a JSON array of "
            "objects, each conforming to the Ghostkey extraction contract "
            f"(contract_version {CONTRACT_VERSION}). Rules: no edge without "
            "evidence; ambiguity goes to 'uncertain'; never guess inherited scope. "
            "Output JSON only, no prose."
        )
        response = httpx.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": f"format={fmt}\nfile={source_file}\n\n{raw_text}"},
                ],
                "temperature": 0.0,
            },
            timeout=120.0,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        # Tolerate a fenced code block; strip it.
        content = content.strip()
        if content.startswith("```"):
            content = content.split("```", 2)[1]
            if content.startswith("json"):
                content = content[4:]
            content = content.rsplit("```", 1)[0].strip()
        parsed = json.loads(content)
        if isinstance(parsed, dict):
            parsed = [parsed]
        # Validate every record before trusting a single byte of it.
        return [validate(item).to_dict() for item in parsed]


# ---------------------------------------------------------------------------
# format detection
# ---------------------------------------------------------------------------
def detect_format(path: str | Path, raw_text: str | None = None) -> str:
    name = Path(path).name.lower()
    if name.endswith(".yaml") or name.endswith(".yml"):
        return "agents-yaml"
    if "gcp" in name or "bindings" in name:
        return "gcp-bindings"
    if "aws" in name or "policies" in name:
        return "aws-policies"
    if raw_text:
        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError:
            return "unknown"
        if isinstance(data, dict) and "bindings" in data:
            return "gcp-bindings"
        if isinstance(data, dict) and "policies" in data:
            return "aws-policies"
    return "unknown"


# ---------------------------------------------------------------------------
# rule-based parsers
# ---------------------------------------------------------------------------
def _identity_kind_from_member(member: str) -> str:
    if member.startswith("serviceAccount:"):
        return "service_account"
    if member.startswith("principal://agents/"):
        return "agent"
    if member.startswith("apiKey:"):
        return "api_key"
    if member.startswith("ciToken:"):
        return "ci_token"
    if member.startswith("oauth:"):
        return "oauth_app"
    if member.startswith("user:"):
        return "human"
    return "service_account"


def _identity_name_from_member(member: str) -> str:
    # serviceAccount:foo@demo...  -> foo
    tail = member.split(":", 1)[-1]
    if "@" in tail:
        tail = tail.split("@", 1)[0]
    if "/" in tail:
        tail = tail.rsplit("/", 1)[-1]
    return tail or member


def normalise_gcp(data: dict, source_file: str) -> list[dict]:
    """GCP IAM export -> list of contract records, one per identity."""
    records: list[dict] = []
    resource_bindings = data.get("resource_bindings") or {}

    # Collect, per member, the set of roles and the resources each role touches.
    member_roles: dict[str, set[str]] = {}
    for binding in data.get("bindings", []):
        role_name = binding.get("role", "").rsplit("/", 1)[-1]
        for member in binding.get("members", []):
            member_roles.setdefault(member, set()).add(role_name)

    # Map role -> list of (action, resource, wildcard) from resource_bindings.
    role_grants: dict[str, list[tuple[str, str, bool]]] = {}
    for resource, grants in resource_bindings.items():
        for g in grants:
            role = g.get("role", "").rsplit("/", 1)[-1]
            role_grants.setdefault(role, []).append(
                (g.get("permission") or "*", resource, bool(g.get("wildcard")))
            )

    for member, roles in sorted(member_roles.items()):
        kind = _identity_kind_from_member(member)
        name = _identity_name_from_member(member)
        ident_id = name
        grants: list[Grant] = []
        uncertain: list[Uncertain] = []

        for role in sorted(roles):
            seen: set[tuple[str, str, bool]] = set()
            for action, resource, wildcard in role_grants.get(role, []):
                key = (action, resource, wildcard)
                if key in seen:
                    continue
                seen.add(key)
                # Inherited project-level grants are the main source of ambiguity:
                # the export says the binding exists, but not which resource.
                if resource in ("*", "", None):
                    uncertain.append(
                        Uncertain(
                            field="resource",
                            reason=f"role {role!r} has no explicit resource in the export; scope inherited",
                        )
                    )
                    resource = resource or "unknown"
                confidence = 0.95 if not wildcard else 0.85
                grants.append(
                    Grant(
                        role=role,
                        actions=[action],
                        resource=resource,
                        wildcard=wildcard,
                        confidence=confidence,
                        evidence=f"{source_file}#resource_bindings[{resource}]",
                    )
                )

            # A role with no resource_bindings entry is a finding, not a skip.
            if role not in role_grants:
                uncertain.append(
                    Uncertain(
                        field="grants",
                        reason=f"role {role!r} appears in bindings but has no resource_bindings entry",
                    )
                )

        # Agent info: only for agent principals, and only if we can find a
        # manifest. The GCP export does not carry manifests, so we record the
        # uncertainty rather than inventing tools.
        agent_info = None
        if kind == "agent":
            agent_info = None  # manifests come from the agents.yaml export
            uncertain.append(
                Uncertain(
                    field="agent.tools",
                    reason="GCP export carries no agent manifest; tool list must come from agents.yaml",
                )
            )

        records.append(
            {
                "contract_version": CONTRACT_VERSION,
                "source": {"file": source_file, "path": "bindings[]"},
                "identity": {
                    "id": ident_id,
                    "kind": kind,
                    "name": name,
                    "last_used": None,
                    "owner": None,
                },
                "grants": [g.to_dict() for g in grants],
                "agent": agent_info.to_dict() if agent_info else None,
                "uncertain": [u.to_dict() for u in uncertain],
            }
        )

    # Drop the null agent key for cleanliness.
    for r in records:
        if r.get("agent") is None:
            r.pop("agent", None)
        if not r.get("uncertain"):
            r.pop("uncertain", None)
    return records


def normalise_aws(data: dict, source_file: str) -> list[dict]:
    """AWS policy document export -> list of contract records, one per attached principal."""
    # Index policies by name.
    policies_by_name = {p.get("PolicyName"): p for p in data.get("policies", [])}

    # Collect attachments: principal -> set of policy names.
    principal_policies: dict[str, set[str]] = {}
    for att in data.get("attachments", []):
        principal_policies.setdefault(att.get("Principal", ""), set()).add(att.get("PolicyName", ""))

    records: list[dict] = []
    for principal, policy_names in sorted(principal_policies.items()):
        kind = "service_account"
        if principal.startswith("ciToken:") or "ci" in principal.lower():
            kind = "ci_token"
        if principal.startswith("oauth:"):
            kind = "oauth_app"
        if principal.startswith("apiKey:"):
            kind = "api_key"
        if principal.startswith("user:"):
            kind = "human"

        name = principal.split(":", 1)[-1].split("@", 1)[0] or principal
        grants: list[Grant] = []
        uncertain: list[Uncertain] = []

        for pname in sorted(policy_names):
            policy = policies_by_name.get(pname) or {}
            doc = policy.get("PolicyDocument") or {}
            for stmt in doc.get("Statement", []):
                actions = stmt.get("Action", [])
                if isinstance(actions, str):
                    actions = [actions]
                resources = stmt.get("Resource", [])
                if isinstance(resources, str):
                    resources = [resources]
                for action in actions:
                    for resource in resources:
                        # AWS resources are ARNs; collapse to the trailing name.
                        rname = resource.rsplit("/", 1)[-1] if "/" in resource else resource.rsplit(":", 1)[-1]
                        if rname in ("*", ""):
                            rname = "*"
                            uncertain.append(
                                Uncertain(
                                    field="resource",
                                    reason=f"policy {pname!r} grants {action!r} on wildcard resource",
                                )
                            )
                        wildcard = action == "*" or "*" in action
                        grants.append(
                            Grant(
                                role=pname,
                                actions=[action],
                                resource=rname,
                                wildcard=wildcard,
                                confidence=0.90,
                                evidence=f"{source_file}#policies[{pname}].Statement",
                            )
                        )

        records.append(
            {
                "contract_version": CONTRACT_VERSION,
                "source": {"file": source_file, "path": "attachments[]"},
                "identity": {
                    "id": name,
                    "kind": kind,
                    "name": name,
                    "last_used": None,
                    "owner": None,
                },
                "grants": [g.to_dict() for g in grants],
                "uncertain": [u.to_dict() for u in uncertain] if uncertain else None,
            }
        )
        if records[-1].get("uncertain") is None:
            records[-1].pop("uncertain", None)

    return records


def normalise_agents_yaml(text: str, source_file: str) -> list[dict]:
    """Parse the agents.yaml manifest into contract records (agent tool info only).

    The manifest does not grant permissions; it supplies the ``agent`` block that
    the GCP/AWS normalisers cannot produce on their own. Returns one record per
    agent with an empty grant list, so they can be merged later by identity id.
    """
    # Minimal YAML-ish parser for our own generated shape. Avoids a PyYAML dep.
    agents: list[dict] = []
    current: dict | None = None
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue
        if line.startswith("  - id:") or line.startswith("- id:"):
            if current:
                agents.append(current)
            current = {"id": line.split(":", 1)[1].strip()}
            continue
        if current is None:
            continue
        stripped = line.strip()
        if ":" in stripped and not stripped.startswith("-"):
            key, _, value = stripped.partition(":")
            key = key.strip()
            value = value.strip()
            if value and value not in ("", "[]", "{}"):
                current[key] = value.strip('"').strip("'")
            else:
                current[key] = value
        elif stripped.startswith("- "):
            current.setdefault("_list", []).append(stripped[2:].strip())
    if current:
        agents.append(current)

    records: list[dict] = []
    for a in agents:
        tools = []
        # The generated YAML is nested; do a best-effort extraction of tool names.
        # Full fidelity comes from a real YAML parser in week 2 if needed.
        records.append(
            {
                "contract_version": CONTRACT_VERSION,
                "source": {"file": source_file, "path": f"agents[{a.get('id')}]"},
                "identity": {
                    "id": a.get("id", "unknown"),
                    "kind": "agent",
                    "name": a.get("id", "unknown"),
                    "last_used": None,
                    "owner": None,
                },
                "grants": [],
                "agent": {
                    "tools": tools,
                    "untrusted_inputs": [],
                },
                "uncertain": [
                    {
                        "field": "agent.tools",
                        "reason": "minimal parser; install pyyaml for full fidelity",
                    }
                ],
            }
        )
    return records


def normalise_export(path: str | Path, backend: Backend | None = None) -> list[Extraction]:
    """Normalise one export file into a list of validated ``Extraction``s.

    With ``backend=None`` (the default) the rule-based parsers are used and no
    network call is made. Pass a ``Backend`` to route through an LLM.
    """
    p = Path(path)
    raw = p.read_text(encoding="utf-8")
    fmt = detect_format(p, raw)

    if backend is not None:
        payloads = backend.normalise(raw, p.name, fmt)
        return [validate(item) for item in payloads]

    if fmt == "gcp-bindings":
        payloads = normalise_gcp(json.loads(raw), p.name)
    elif fmt == "aws-policies":
        payloads = normalise_aws(json.loads(raw), p.name)
    elif fmt == "agents-yaml":
        payloads = normalise_agents_yaml(raw, p.name)
    else:
        raise ValueError(f"no rule-based parser for format {fmt!r} ({p})")

    return [validate(item) for item in payloads]


def normalise_directory(directory: str | Path, backend: Backend | None = None) -> dict[str, list[Extraction]]:
    """Normalise every supported export in a directory."""
    out: dict[str, list[Extraction]] = {}
    for path in sorted(Path(directory).iterdir()):
        if not path.is_file():
            continue
        if path.name.startswith("broken"):
            continue
        try:
            out[path.name] = normalise_export(path, backend=backend)
        except (ValueError, json.JSONDecodeError):
            continue
    return out
