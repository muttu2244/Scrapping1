#!/usr/bin/env bash
# Ghostkey — week-1 smoke test.
#
#   bash scripts/smoke_test.sh
#
# Generates the synthetic estate, emits the export formats, validates and writes
# the Neo4j load, then diffs Q1-Q6 against the planted answer key. Costs nothing
# and needs no credentials. Exit status is the test result.
#
# Requires only a Python 3.10+ interpreter. Set PYTHON to override.

set -euo pipefail

cd "$(dirname "$0")/.."
PY="${PYTHON:-python}"

step() {
  printf '\n=== %s ===\n' "$1"
}

fail() {
  printf '\nSMOKE TEST FAILED: %s\n' "$1" >&2
  exit 1
}

step "1/5 generate estate"
"$PY" scripts/gen_identity_estate.py || fail "estate generation"

step "2/5 emit export formats"
"$PY" scripts/gen_exports.py || fail "export generation"

step "3/5 validate + write Neo4j load"
"$PY" scripts/load_graph.py || fail "graph load"

step "4/5 verify Q1-Q6 against ground truth"
"$PY" scripts/run_queries.py --verify || fail "ground-truth verification"

step "5/5 demo path (agent-support-bot)"
"$PY" scripts/run_queries.py --identity agent-support-bot || fail "demo output"

step "6/6 unit tests (contract, normaliser, confirmation queue)"
"$PY" -m pytest || fail "unit tests"

printf '\nSMOKE TEST PASSED\n'
