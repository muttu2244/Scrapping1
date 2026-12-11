#!/usr/bin/env python
"""Run Q1-Q6 locally, or verify them against the planted answer key.

    python scripts/run_queries.py --identity agent-support-bot
    python scripts/run_queries.py --query q2
    python scripts/run_queries.py --verify

``--verify`` diffs the engine's output against ``docs/ground_truth.json`` and
exits non-zero on any mismatch, so it can gate the smoke test.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ghostkey import engine, estate  # noqa: E402

TRUTH_PATH = Path("docs/ground_truth.json")
MAX_HOPS = 6


# ---------------------------------------------------------------------------
# display
# ---------------------------------------------------------------------------
def _rule(title: str) -> None:
    print(f"\n{title}")
    print("-" * len(title))


def show_q1(rows) -> None:
    if not rows:
        print("  no crown-jewel path")
        return
    for row in rows:
        print(
            f"  {row['hops']} hop(s)  {row['sensitivity']:9s}  {row['resource']}"
        )
        print(f"      path: {' -> '.join(row['path'])}")
        for hop, evidence in enumerate(row["evidence"], 1):
            print(f"        {hop}. {evidence}")


def show_q2(rows) -> None:
    if not rows:
        print("  no injectable agent reaches a write permission")
        return
    for row in rows:
        print(f"  {row['agent']}  inputs={row['untrusted_inputs']}")
        print(f"      tools:     {', '.join(row['tools']) or '-'}")
        print(f"      can write: {', '.join(row['writable_resources'])}")
        print(f"      actions:   {', '.join(row['actions'])}")


def show_q3(rows) -> None:
    for row in rows:
        print(
            f"  {row['identity']:24s} last_used={str(row['last_used']):12s} "
            f"owner={row['owner']:10s} resources={row['resource_count']}"
        )


def show_q4(rows) -> None:
    for row in rows:
        print(f"  {row['hops']} hop(s)  {row['target']}")
        print(f"      path: {' -> '.join(row['path'])}")


def show_q5(result) -> None:
    print(f"  identity:   {result['identity']}")
    print(f"  risk score: {result['risk_score']}")
    for row in result["by_sensitivity"]:
        print(
            f"    {row['sensitivity']:9s} reachable={row['reachable']:<4d} "
            f"points={row['risk_points']}"
        )


def show_q6(rows) -> None:
    for row in rows:
        print(
            f"  {row['identity']:24s} owner={row['owner']:10s} "
            f"actions={','.join(row['actions'])} scope={row['scope_count']}"
        )


def run_single(graph, which: str, identity: str) -> None:
    as_of = estate.AS_OF
    if which == "q1":
        _rule(f"Q1 - crown-jewel reach from {identity}")
        show_q1(engine.q1_reach(graph, identity, MAX_HOPS))
    elif which == "q2":
        _rule("Q2 - agents reachable from untrusted input that can write")
        show_q2(engine.q2_injection(graph))
    elif which == "q3":
        _rule(f"Q3 - dormant but privileged (unused > {estate.DORMANT_DAYS} days)")
        show_q3(engine.q3_dormant(graph, as_of, estate.DORMANT_DAYS))
    elif which == "q4":
        _rule(f"Q4 - shortest escalation path from {identity}")
        show_q4(engine.q4_escalation(graph, identity, MAX_HOPS))
    elif which == "q5":
        _rule(f"Q5 - blast radius of {identity}")
        show_q5(engine.q5_blast_radius(graph, identity, MAX_HOPS))
    elif which == "q6":
        _rule("Q6 - wildcard and unowned identities")
        show_q6(engine.q6_wildcard_unowned(graph))
    else:
        raise SystemExit(f"unknown query: {which}")


# ---------------------------------------------------------------------------
# verification
# ---------------------------------------------------------------------------
def verify(graph, truth) -> list[str]:
    failures: list[str] = []

    def check(ok: bool, label: str, detail: str = "") -> None:
        if ok:
            print(f"  PASS  {label}")
        else:
            print(f"  FAIL  {label}" + (f" - {detail}" if detail else ""))
            failures.append(label)

    _rule("Invariants")

    # 1. No relationship without evidence, anywhere.
    bare = [e for e in graph.edges if not (e.evidence or "").strip()]
    check(not bare, "every relationship carries evidence", f"{len(bare)} without")

    # 2. The answer key describes the graph actually built.
    counts = graph.counts()["by_label"]
    check(
        counts.get("Identity") == truth["estate"]["identities"],
        "identity count matches ground truth",
        f"{counts.get('Identity')} != {truth['estate']['identities']}",
    )
    check(
        counts.get("Resource") == truth["estate"]["resources"],
        "resource count matches ground truth",
        f"{counts.get('Resource')} != {truth['estate']['resources']}",
    )
    check(
        counts.get("Agent") == truth["estate"]["agents"],
        "agent count matches ground truth",
    )

    # 3. The nine crown jewels are exactly the ones declared.
    declared = set(truth["crown_jewels"]["regulated"]) | set(truth["crown_jewels"]["pii"])
    actual = {
        n.get("name")
        for n in graph.by_label("Resource")
        if n.get("sensitivity") in ("pii", "regulated")
    }
    check(declared == actual, "crown-jewel set matches declaration", f"declared={sorted(declared)} actual={sorted(actual)}")
    check(len(actual) == 9, "nine crown jewels", f"{len(actual)}")

    _rule("Planted chains")

    for chain in truth["planted_chains"]:
        start = chain["start"]
        rows = engine.q1_reach(graph, start, MAX_HOPS)
        reached = {r["resource"]: r for r in rows}
        expected = chain["expect_reach"]

        missing = sorted(set(expected) - set(reached))
        check(not missing, f"{chain['id']}: all expected targets reached", f"missing {missing}")

        if chain.get("exact"):
            extra = sorted(set(reached) - set(expected))
            check(not extra, f"{chain['id']}: no unplanted crown-jewel reach", f"extra {extra}")

        for target, want in expected.items():
            got = reached.get(target)
            if not got:
                continue
            check(
                got["hops"] == want["hops"],
                f"{chain['id']}: {target} at {want['hops']} hop(s)",
                f"engine says {got['hops']}",
            )
            check(
                got["sensitivity"] == want["sensitivity"],
                f"{chain['id']}: {target} sensitivity '{want['sensitivity']}'",
                f"engine says {got['sensitivity']}",
            )
            check(
                len(got["evidence"]) == got["hops"],
                f"{chain['id']}: {target} has evidence for every hop",
            )

        q4 = engine.q4_escalation(graph, start, MAX_HOPS)
        check(bool(q4), f"{chain['id']}: Q4 finds a regulated target")

    _rule("Expected findings")

    q2_agents = {r["agent"] for r in engine.q2_injection(graph)}
    for agent in truth["expected_findings"]["q2_injection_agents"]:
        check(agent in q2_agents, f"Q2 flags {agent}", f"got {sorted(q2_agents)}")

    q3_ids = {r["identity"] for r in engine.q3_dormant(graph, estate.AS_OF, estate.DORMANT_DAYS)}
    for ident in truth["expected_findings"]["q3_dormant_privileged"]:
        check(ident in q3_ids, f"Q3 flags {ident}")

    q6_rows = engine.q6_wildcard_unowned(graph)
    q6_unowned = {r["identity"] for r in q6_rows if r["owner"] == "UNOWNED"}
    for ident in truth["expected_findings"]["q6_unowned"]:
        check(ident in q6_unowned, f"Q6 reports {ident} as UNOWNED")

    # 4. Precision: every Q1/Q4 path is fully evidenced — no inferred hops.
    inferred = 0
    for ident in graph.by_label("Identity"):
        for row in engine.q1_reach(graph, ident.id, MAX_HOPS):
            if len(row["evidence"]) != row["hops"] or any(
                e.startswith("inferred") for e in row["evidence"]
            ):
                inferred += 1
    check(inferred == 0, "path precision 100% (no unevidenced hops)", f"{inferred} path(s)")

    return failures


# ---------------------------------------------------------------------------
def summary(graph, truth) -> None:
    crown_total = truth["crown_jewels"]["total"]
    reach = engine.crown_jewel_reach(graph, MAX_HOPS)
    top = reach[0] if reach else None
    q2 = engine.q2_injection(graph)
    q3 = engine.q3_dormant(graph, estate.AS_OF, estate.DORMANT_DAYS)
    q6 = engine.q6_wildcard_unowned(graph)
    unowned = [r for r in q6 if r["owner"] == "UNOWNED"]
    identities = len(graph.by_label("Identity"))

    _rule("Headline numbers")
    if top:
        print(
            f"  1 token reaches {top['crown_jewels']} of {crown_total} crown jewels "
            f"in {top['min_hops']} hops  ({top['identity']})"
        )
    print(f"  {len(reach)} of {identities} identities reach at least one crown jewel")
    print(f"  {len(q2)} agent(s) reachable from untrusted input can write")
    print(f"  {len(q3)} privileged identity/identities unused for {estate.DORMANT_DAYS}+ days")
    print(f"  {len(unowned)} unowned identity/identities holding wildcard scope")
    print(f"\n  snapshot: {estate.AS_OF.isoformat()} | seed {estate.SEED} | synthetic")


# ---------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--identity", default="agent-support-bot")
    parser.add_argument("--query", choices=[f"q{i}" for i in range(1, 7)])
    parser.add_argument("--all", action="store_true", help="print all six queries")
    parser.add_argument("--verify", action="store_true", help="diff against ground truth")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args()

    graph, truth = estate.build()

    if args.verify:
        failures = verify(graph, truth)
        summary(graph, truth)
        if failures:
            print(f"\n{len(failures)} check(s) FAILED")
            return 1
        print("\nall checks passed")
        return 0

    if args.query:
        if args.json:
            payload = {
                "q1": lambda: engine.q1_reach(graph, args.identity, MAX_HOPS),
                "q2": lambda: engine.q2_injection(graph),
                "q3": lambda: engine.q3_dormant(graph, estate.AS_OF, estate.DORMANT_DAYS),
                "q4": lambda: engine.q4_escalation(graph, args.identity, MAX_HOPS),
                "q5": lambda: engine.q5_blast_radius(graph, args.identity, MAX_HOPS),
                "q6": lambda: engine.q6_wildcard_unowned(graph),
            }[args.query]()
            print(json.dumps(payload, indent=2, default=str))
        else:
            run_single(graph, args.query, args.identity)
        return 0

    for which in [f"q{i}" for i in range(1, 7)]:
        run_single(graph, which, args.identity)
    summary(graph, truth)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
