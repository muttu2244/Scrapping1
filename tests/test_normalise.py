"""Tests for the export normalisers."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ghostkey import estate, exports
from ghostkey.contract import ContractError, validate
from ghostkey.normalise import (
    detect_format,
    normalise_directory,
    normalise_export,
)


@pytest.fixture
def export_dir(tmp_path: Path) -> Path:
    graph, _ = estate.build()
    out = tmp_path / "exports"
    exports.write_all(graph, out)
    return out


def test_detect_format_by_name(export_dir: Path):
    assert detect_format(export_dir / "gcp-bindings.json") == "gcp-bindings"
    assert detect_format(export_dir / "aws-policies.json") == "aws-policies"
    assert detect_format(export_dir / "agents.yaml") == "agents-yaml"


def test_gcp_normaliser_validates(export_dir: Path):
    extractions = normalise_export(export_dir / "gcp-bindings.json")
    assert extractions, "gcp normaliser produced no records"
    for ext in extractions:
        # re-validate the serialised form, which is what a consumer sees
        validate(ext.to_dict())


def test_gcp_normaliser_covers_all_members(export_dir: Path):
    extractions = normalise_export(export_dir / "gcp-bindings.json")
    ids = {e.identity["id"] for e in extractions}
    # The handcrafted estate has at least these identities in the GCP export.
    # (Agents are not in the GCP export: they hold no roles directly, they call
    # tools that do. They live in agents.yaml instead.)
    assert "sa-support-bot" in ids
    assert "sa-legacy-backup" in ids
    # Every identity must carry at least one grant or an uncertainty entry.
    for ext in extractions:
        assert ext.grants or ext.uncertain, f"{ext.identity['id']} has neither grants nor uncertain"


def test_gcp_normaliser_flags_inherited_scope(tmp_path: Path):
    from ghostkey.normalise import normalise_gcp

    payload = {
        "kind": "gcp-iam-export",
        "bindings": [
            {"role": "projects/demo/roles/mystery-role", "members": ["serviceAccount:sa-mystery@demo.iam.gserviceaccount.com"]}
        ],
        "resource_bindings": {
            "payments-db": [
                {"role": "projects/demo/roles/mystery-role", "permission": "db.read",
                 "wildcard": False, "member": "serviceAccount:sa-mystery@demo.iam.gserviceaccount.com"}
            ]
        },
    }
    # Remove the only resource binding to simulate an inherited/project-level grant.
    payload["resource_bindings"] = {}
    records = normalise_gcp(payload, "synthetic.json")
    assert records and records[0]["uncertain"], "inherited scope must be flagged"
    fields = {u["field"] for u in records[0]["uncertain"]}
    assert "grants" in fields


def test_agents_yaml_flags_manifest_uncertainty(export_dir: Path):
    extractions = normalise_export(export_dir / "agents.yaml")
    assert extractions, "agents normaliser produced no records"
    for ext in extractions:
        assert ext.uncertain, f"{ext.identity['id']} has no uncertainty entry"
        fields = {u.field for u in ext.uncertain}
        assert "agent.tools" in fields


def test_aws_normaliser_validates(export_dir: Path):
    extractions = normalise_export(export_dir / "aws-policies.json")
    assert extractions
    for ext in extractions:
        validate(ext.to_dict())


def test_aws_normaliser_wildcard_flagged(export_dir: Path):
    extractions = normalise_export(export_dir / "aws-policies.json")
    wildcard_grants = [g for e in extractions for g in e.grants if g.wildcard]
    assert wildcard_grants, "AWS export contains wildcard policies; normaliser must surface them"


def test_agents_yaml_normaliser(export_dir: Path):
    extractions = normalise_export(export_dir / "agents.yaml")
    assert extractions
    for ext in extractions:
        validate(ext.to_dict())
        assert ext.identity["kind"] == "agent"


def test_normalise_directory_skips_broken(export_dir: Path):
    # Add a malformed file to prove the directory walker skips it.
    (export_dir / "broken-export.json").write_text("{not json", encoding="utf-8")
    result = normalise_directory(export_dir)
    assert "broken-export.json" not in result
    assert "gcp-bindings.json" in result


def test_broken_export_raises(export_dir: Path):
    broken = export_dir / "broken-export.json"
    broken.write_text("{not json", encoding="utf-8")
    with pytest.raises((ValueError, Exception)):
        normalise_export(broken)


def test_no_grant_without_evidence(export_dir: Path):
    extractions = normalise_export(export_dir / "gcp-bindings.json")
    for ext in extractions:
        for grant in ext.grants:
            assert grant.evidence and grant.evidence.strip(), f"grant without evidence in {ext.identity['id']}"


def test_confidence_in_range(export_dir: Path):
    extractions = normalise_export(export_dir / "gcp-bindings.json")
    for ext in extractions:
        for grant in ext.grants:
            assert 0.0 <= grant.confidence <= 1.0
