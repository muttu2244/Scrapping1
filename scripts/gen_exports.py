#!/usr/bin/env python
"""Emit the estate in the export dialects a real audit receives.

    python scripts/gen_exports.py

Produces ``data/exports/gcp-bindings.json``, ``aws-policies.json``,
``agents.yaml`` and a deliberately truncated ``broken-export.json`` that the
week-2 normaliser must reject instead of guessing at.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ghostkey import estate, exports  # noqa: E402

REQUIRED = ("bindings", "policies", "agents", "agents_count")


def main() -> int:
    graph, _ = estate.build()
    written = exports.write_all(graph)

    for label, path in written.items():
        print(f"{label:8s} {path}  ({path.stat().st_size} bytes)")

    # The malformed export must actually be malformed. If it ever parses, the
    # fixture has stopped testing what it claims to test.
    try:
        json.loads(written["broken"].read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"broken   rejected as designed: {exc.msg}")
    else:
        print("broken   ERROR: the malformed export parses cleanly")
        return 1

    # Sanity-check the two machine-readable exports.
    gcp = json.loads(written["gcp"].read_text(encoding="utf-8"))
    aws = json.loads(written["aws"].read_text(encoding="utf-8"))
    print(f"gcp      {len(gcp['bindings'])} role bindings")
    print(f"aws      {len(aws['policies'])} policies, {len(aws['attachments'])} attachments")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
