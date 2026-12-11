"""Tests for the extraction contract validator."""

from __future__ import annotations

import pytest

from ghostkey.contract import CONTRACT_VERSION, ContractError, validate


def _valid():
    return {
        "contract_version": CONTRACT_VERSION,
        "source": {"file": "iam/x.json", "path": "bindings[0]"},
        "identity": {"id": "sa-x", "kind": "service_account", "name": "x", "last_used": "2026-01-01"},
        "grants": [
            {
                "role": "roles/viewer",
                "actions": ["db.read"],
                "resource": "payments-db",
                "wildcard": False,
                "confidence": 0.95,
                "evidence": "iam/x.json#bindings[0]",
            }
        ],
    }


def test_valid_payload():
    ext = validate(_valid())
    assert ext.identity["id"] == "sa-x"
    assert len(ext.grants) == 1
    assert ext.uncertain == []


def test_missing_required_key():
    p = _valid()
    del p["grants"]
    with pytest.raises(ContractError, match="missing required key"):
        validate(p)


def test_wrong_version():
    p = _valid()
    p["contract_version"] = "0.9"
    with pytest.raises(ContractError, match="contract_version"):
        validate(p)


def test_unknown_top_level_key():
    p = _valid()
    p["extra"] = 1
    with pytest.raises(ContractError, match="unknown top-level"):
        validate(p)


def test_bad_identity_kind():
    p = _valid()
    p["identity"]["kind"] = "robot"
    with pytest.raises(ContractError, match="identity.kind"):
        validate(p)


def test_confidence_out_of_range():
    p = _valid()
    p["grants"][0]["confidence"] = 1.5
    with pytest.raises(ContractError, match="confidence"):
        validate(p)


def test_confidence_bool_rejected():
    p = _valid()
    p["grants"][0]["confidence"] = True
    with pytest.raises(ContractError, match="confidence"):
        validate(p)


def test_empty_evidence_rejected():
    p = _valid()
    p["grants"][0]["evidence"] = "   "
    with pytest.raises(ContractError, match="evidence"):
        validate(p)


def test_wildcard_must_be_bool():
    p = _valid()
    p["grants"][0]["wildcard"] = "yes"
    with pytest.raises(ContractError, match="wildcard"):
        validate(p)


def test_uncertain_entry_validated():
    p = _valid()
    p["uncertain"] = [{"field": "resource", "reason": "inherited"}]
    ext = validate(p)
    assert len(ext.uncertain) == 1


def test_uncertain_missing_reason():
    p = _valid()
    p["uncertain"] = [{"field": "resource"}]
    with pytest.raises(ContractError, match="reason"):
        validate(p)


def test_grants_must_be_list():
    p = _valid()
    p["grants"] = "nope"
    with pytest.raises(ContractError, match="grants must be a list"):
        validate(p)


def test_source_file_non_empty():
    p = _valid()
    p["source"]["file"] = ""
    with pytest.raises(ContractError, match="source.file"):
        validate(p)
