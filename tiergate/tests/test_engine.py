"""Tests for the Tiergate query engine."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tiergate"))

from tiergate import estate, engine  # noqa: E402


def test_q1_dark_data():
    g, truth, _ = estate.build()
    r = engine.q1_dark_data(g)
    assert len(r) >= 20
    dark = {x["volume"] for x in r}
    for v in truth["planted_defects"]["dark_volumes"]:
        assert v in dark


def test_q2_mistiered():
    g, truth, _ = estate.build()
    r = engine.q2_mistiered(g)
    cold = {x["volume"] for x in r if x["finding"] == "cold_on_expensive"}
    hot = {x["volume"] for x in r if x["finding"] == "hot_on_cheap"}
    assert len(cold) >= 15
    assert len(hot) >= 4
    for v in truth["planted_defects"]["cold_tier0_volumes"][:5]:
        assert v in cold
    for v in truth["planted_defects"]["hot_archive_volumes"]:
        assert v in hot


def test_q3_retirement_blast_radius():
    g, truth, _ = estate.build()
    rows, vols = engine.q3_retirement_blast_radius(g, "array-legacy-eol")
    assert len(vols) > 0
    assert len(rows) >= 1


def test_q4_undocumented_consumers():
    g, truth, _ = estate.build()
    r = engine.q4_undocumented_consumers(g, truth["planted_defects"]["undocumented_consumer_volumes"])
    assert len(r) == 3
    assert all(x["evidence"] for x in r)


def test_q5_hot_path():
    g, _, _ = estate.build()
    r = engine.q5_hot_path(g, "vol-042")
    assert len(r) >= 1
    assert "vol-042" in r[0]["chain"]


def test_q6_protection_drift():
    g, _, _ = estate.build()
    r = engine.q6_protection_drift(g, 365)
    assert len(r) >= 5


def test_evidence_on_every_edge():
    g, _, _ = estate.build()
    assert all(e.evidence and e.evidence.strip() for e in g.edges)


def test_waste_summary_positive():
    g, _, _ = estate.build()
    assert engine.waste_summary(g) > 0
