"""The extraction contract every normaliser must produce.

One fixed shape, versioned. A normaliser may be a rule engine, a language
model, or a human with a spreadsheet: if it does not emit this shape, the rest
of Ghostkey cannot use it, and the validation below is what says so.

Version 1.0. Breaking changes bump the minor version and land in a new file;
the validator always checks ``contract_version`` first.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

CONTRACT_VERSION = "1.0"

IDENTITY_KINDS = {"service_account", "agent", "api_key", "ci_token", "oauth_app", "human"}
RESOURCE_SENSITIVITIES = {"public", "internal", "pii", "regulated"}

REQUIRED_TOP = {"contract_version", "source", "identity", "grants"}
ALLOWED_TOP = REQUIRED_TOP | {"agent", "uncertain"}


class ContractError(ValueError):
    """The payload does not conform to the Ghostkey extraction contract."""


@dataclass
class Source:
    file: str
    path: str

    def to_dict(self) -> dict:
        return {"file": self.file, "path": self.path}


@dataclass
class Grant:
    role: str
    actions: list[str]
    resource: str
    wildcard: bool
    confidence: float
    evidence: str

    def to_dict(self) -> dict:
        return {
            "role": self.role,
            "actions": list(self.actions),
            "resource": self.resource,
            "wildcard": bool(self.wildcard),
            "confidence": round(float(self.confidence), 4),
            "evidence": self.evidence,
        }


@dataclass
class AgentInfo:
    tools: list[dict]
    untrusted_inputs: list[str]

    def to_dict(self) -> dict:
        return {"tools": self.tools, "untrusted_inputs": list(self.untrusted_inputs)}


@dataclass
class Uncertain:
    field: str
    reason: str

    def to_dict(self) -> dict:
        return {"field": self.field, "reason": self.reason}


@dataclass
class Extraction:
    contract_version: str
    source: Source
    identity: dict
    grants: list[Grant]
    agent: AgentInfo | None = None
    uncertain: list[Uncertain] = field(default_factory=list)

    def to_dict(self) -> dict:
        out = {
            "contract_version": self.contract_version,
            "source": self.source.to_dict(),
            "identity": self.identity,
            "grants": [g.to_dict() for g in self.grants],
        }
        if self.agent is not None:
            out["agent"] = self.agent.to_dict()
        if self.uncertain:
            out["uncertain"] = [u.to_dict() for u in self.uncertain]
        return out

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)


# ---------------------------------------------------------------------------
# validation
# ---------------------------------------------------------------------------
def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ContractError(message)


def validate(payload: Any) -> Extraction:
    """Validate a raw dict and return a typed ``Extraction``.

    Raises ``ContractError`` with a human-readable reason on any failure. The
    reason names the field, so a normaliser that produces a bad payload can be
    fixed without reading this function.
    """
    _require(isinstance(payload, dict), "payload must be a JSON object")
    _require(
        set(payload.keys()) <= ALLOWED_TOP,
        f"unknown top-level keys: {sorted(set(payload.keys()) - ALLOWED_TOP)}",
    )
    for key in REQUIRED_TOP:
        _require(key in payload, f"missing required key: {key!r}")

    _require(
        payload["contract_version"] == CONTRACT_VERSION,
        f"contract_version must be {CONTRACT_VERSION!r}, got {payload['contract_version']!r}",
    )

    src = payload["source"]
    _require(isinstance(src, dict), "source must be an object")
    _require(isinstance(src.get("file"), str) and src["file"], "source.file must be a non-empty string")
    _require(isinstance(src.get("path"), str) and src["path"], "source.path must be a non-empty string")

    ident = payload["identity"]
    _require(isinstance(ident, dict), "identity must be an object")
    _require(isinstance(ident.get("id"), str) and ident["id"], "identity.id must be a non-empty string")
    _require(ident.get("kind") in IDENTITY_KINDS, f"identity.kind must be one of {sorted(IDENTITY_KINDS)}")
    _require(isinstance(ident.get("name"), str) and ident["name"], "identity.name must be a non-empty string")
    if "last_used" in ident and ident["last_used"] is not None:
        _require(isinstance(ident["last_used"], str), "identity.last_used must be a string or null")

    grants = payload["grants"]
    _require(isinstance(grants, list), "grants must be a list")
    parsed_grants: list[Grant] = []
    for i, grant in enumerate(grants):
        _require(isinstance(grant, dict), f"grants[{i}] must be an object")
        for key in ("role", "actions", "resource", "wildcard", "confidence", "evidence"):
            _require(key in grant, f"grants[{i}] missing {key!r}")
        _require(isinstance(grant["role"], str) and grant["role"], f"grants[{i}].role must be a non-empty string")
        _require(isinstance(grant["actions"], list) and all(isinstance(a, str) for a in grant["actions"]), f"grants[{i}].actions must be a list of strings")
        _require(isinstance(grant["resource"], str) and grant["resource"], f"grants[{i}].resource must be a non-empty string")
        _require(isinstance(grant["wildcard"], bool), f"grants[{i}].wildcard must be a boolean")
        _require(isinstance(grant["confidence"], (int, float)) and not isinstance(grant["confidence"], bool), f"grants[{i}].confidence must be a number")
        _require(0.0 <= float(grant["confidence"]) <= 1.0, f"grants[{i}].confidence must be in [0, 1]")
        _require(isinstance(grant["evidence"], str) and grant["evidence"].strip(), f"grants[{i}].evidence must be a non-empty string")
        parsed_grants.append(
            Grant(
                role=grant["role"],
                actions=list(grant["actions"]),
                resource=grant["resource"],
                wildcard=bool(grant["wildcard"]),
                confidence=float(grant["confidence"]),
                evidence=grant["evidence"].strip(),
            )
        )

    agent = None
    if "agent" in payload and payload["agent"] is not None:
        a = payload["agent"]
        _require(isinstance(a, dict), "agent must be an object")
        _require(isinstance(a.get("tools"), list), "agent.tools must be a list")
        _require(isinstance(a.get("untrusted_inputs"), list), "agent.untrusted_inputs must be a list")
        for t in a["tools"]:
            _require(isinstance(t, dict), "agent.tools entries must be objects")
            _require(isinstance(t.get("name"), str) and t["name"], "tool.name must be a non-empty string")
        agent = AgentInfo(tools=list(a["tools"]), untrusted_inputs=list(a["untrusted_inputs"]))

    uncertain: list[Uncertain] = []
    if "uncertain" in payload and payload["uncertain"] is not None:
        _require(isinstance(payload["uncertain"], list), "uncertain must be a list")
        for i, u in enumerate(payload["uncertain"]):
            _require(isinstance(u, dict), f"uncertain[{i}] must be an object")
            _require(isinstance(u.get("field"), str) and u["field"], f"uncertain[{i}].field must be a non-empty string")
            _require(isinstance(u.get("reason"), str) and u["reason"], f"uncertain[{i}].reason must be a non-empty string")
            uncertain.append(Uncertain(field=u["field"], reason=u["reason"]))

    return Extraction(
        contract_version=payload["contract_version"],
        source=Source(file=src["file"], path=src["path"]),
        identity=ident,
        grants=parsed_grants,
        agent=agent,
        uncertain=uncertain,
    )


def validate_file(path: str | Path) -> Extraction:
    text = Path(path).read_text(encoding="utf-8")
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ContractError(f"{path}: invalid JSON ({exc.msg})") from exc
    return validate(payload)


def is_valid(payload: Any) -> bool:
    try:
        validate(payload)
    except ContractError:
        return False
    return True
