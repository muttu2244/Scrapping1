# Ghostkey

**A blast-radius map for machine identities.** Click any token, service account
or AI agent and see the shortest path to your crown jewels — with file-level
evidence for every hop.

Recent bank, exchange and crypto losses did not start with malware. They started
with a key or a session token that had far more reach than anyone knew. The
compromise is rarely the interesting part. **The reach is.**

Ghostkey is an **audit and simulation** tool. It consumes exports — IAM policy
JSON, SCIM inventories, agent manifests — and never authenticates to the estate
it is auditing. No credentials to leak, no blast radius of its own.

---

## Status: week 1 complete, zero credits spent

This repository currently holds the week-1 scaffold from the build blueprint:
schema, a seeded synthetic estate with three planted escalation chains, a
loader, the six queries, a ground-truth answer key, a threat model, and a smoke
test that passes.

No Google Cloud, Neo4j or Nebius spend yet. Week 1 was designed to prove the
graph is right before a single rupee is committed.

### Quick start

```bash
bash scripts/smoke_test.sh
```

Runs the whole thing: generates the estate, emits the export formats, validates
and writes the Neo4j load, verifies Q1–Q6 against the planted answer key, then
prints the demo path. Standard library only — no venv, no dependencies, no
network, no credentials.

Requires Python 3.10+. Set `PYTHON=/path/to/python` if `python` is not on PATH.

---

## What the smoke test proves

Every run asserts 48 checks plus 37 unit tests and exits non-zero on any failure. Current output,
on the generated 300-identity estate:

```
Invariants
  PASS  every relationship carries evidence
  PASS  identity count matches ground truth
  PASS  crown-jewel set matches declaration
  PASS  nine crown jewels

Planted chains
  PASS  chain-1: payments-db at 5 hop(s), keyvault at 6 hop(s)
  PASS  chain-2: keyvault at 4 hop(s), payment-api at 4 hop(s)
  PASS  chain-3: keyvault at 3 hop(s), payment-api at 3 hop(s)
  PASS  every expected target has evidence for every hop

Expected findings
  PASS  Q2 flags agent-support-bot and agent-billing-assistant
  PASS  Q3 flags sa-legacy-backup and api-key-partner-sync
  PASS  Q6 reports both as UNOWNED
  PASS  path precision 100% (no unevidenced hops)
```

### Headline numbers

| Metric | Value |
|---|---|
| Estate | 300 identities · 12 agents · 60 roles · 40 resources · 12 tools · 965 edges |
| **Crown-jewel reach** | **1 token reaches 4 of 9 crown jewels in 5 hops** (`agent-support-bot`) |
| Identities reaching any crown jewel | 22 of 300 |
| Agents reachable from untrusted input that can write | 4 |
| Privileged, unused 90+ days | 42 |
| Unowned, holding wildcard scope | 18 |
| Path precision | 100% — every hop evidenced |

The demo path, straight from the run:

```
agent-support-bot
  -> crm_lookup                 agents/support-bot.json#tools[0]
  -> sa-support-bot             agents/manifests/crm-lookup.json#tools[0].holds_identity
  -> support-db-writer          iam/sa-support-bot.json#bindings[0]
  -> db.write@payments-db       roles/support-db-writer.json#permissions[1]
  -> payments-db                roles/support-db-writer.json#permissions[1].resource
```

That is the whole product in five lines: an AI agent, a tool it calls, a token
the tool silently holds, a role nobody re-reviewed, and a payments database.

---

## Layout

```
ghostkey/
  model.py        graph primitives; refuses any edge without evidence
  estate.py       seeded 300-identity estate + 3 planted chains + answer key
  engine.py       Q1-Q6 in pure Python (same semantics as the Cypher files)
  exports.py      GCP-style JSON, AWS-style JSON, YAML manifests, one malformed file
  contract.py     extraction contract v1.0 + validator (stdlib)
  normalise.py    rule-based GCP/AWS normalisers + optional Nebius backend
  confirm.py      human confirmation queue for uncertain extractions
  neo4j_load.py   idempotent MERGE loader; writes data/load.cypher
scripts/
  gen_identity_estate.py   -> data/estate.json, docs/ground_truth.json
  gen_exports.py           -> data/exports/*
  load_graph.py            validate + write data/load.cypher  [--neo4j]
  run_queries.py           --query q1..q6 | --verify | --json
  smoke_test.sh            all of the above, end to end
graph/
  schema.cypher            constraints + indexes for AuraDB
  queries/q1..q6.cypher    the six questions, for the Neo4j path
docs/
  threat-model.md          scope boundary, written before the code
  ground_truth.json        generated answer key (planted chains + expectations)
```

`data/` is generated and gitignored: it is reproducible from the seed, so
committing it would only invite drift.

---

## The six questions

| Query | Question | Why it is the one that matters |
|---|---|---|
| **Q1** | What can this identity reach, and how far? | The core simulation. Shortest path per crown jewel, cycle-safe, capped at 6 hops. |
| **Q2** | Which agents reachable from untrusted input can *write*? | The AI-era question. Most tools cannot ask it because they do not model agents as identities. |
| **Q3** | Which privileged identities are unused? | The leaked-key class: nobody uses it, nobody watches it. |
| **Q4** | Shortest escalation path to a crown jewel. | The demo's path proof, with evidence on every hop. |
| **Q5** | Blast radius of one compromised identity. | Impact scoring for the report: count weighted by sensitivity. |
| **Q6** | Wildcard and unowned identities. | The boring findings that cause most incidents. |

Two fixes were made to the blueprint's original Cypher while implementing it:
`resource_scope` lives on the **Role**, not the Permission (Q6), and the write
predicate has to catch namespaced actions like `db.write` and `bucket.delete`,
not just the bare verb (Q2/Q3). Both are corrected in the `.cypher` files and
mirrored in `engine.py`.

---

## Neo4j path

```bash
python scripts/load_graph.py            # validate, write data/load.cypher
pip install neo4j
cp .env.example .env                    # fill NEO4J_URI / NEO4J_PASSWORD
python scripts/load_graph.py --neo4j    # push
```

Then run `graph/schema.cypher` in AuraDB Browser followed by `data/load.cypher`,
or let the loader do both. AuraDB Free (200k nodes / 400k relationships) holds
this estate roughly 200 times over; Pro is for the demo week only, not the build.

---

## Design rules that are enforced in code, not in a style guide

1. **No edge without evidence.** `Graph.add_edge` raises `EvidenceError` if a
   relationship has no citation, and `scripts/load_graph.py` re-checks before
   writing. A finding that cannot survive "where did you see that?" is a rumour.
2. **Ambiguity goes to `uncertain`, never to a guess.** Inheritance and
   project-level grants are resolved by a documented rule, not model confidence.
3. **Precision over recall, deliberately.** 100% of flagged paths must be real.
   A security tool that cries wolf teaches reviewers to skim.
4. **Synthetic data only.** The published estate is generated from seed 1337.
   No real tenant export is ever read, which is why the numbers can be published.

---

## What it is not

- Not a prompt-injection fix. It shows which agents *would* matter if injected.
- Not runtime detection or blocking. Snapshots only, no telemetry, no agents.
- Not a vulnerability scanner. A CVE with no reachable path is noise.
- Not a compliance certification. It produces evidence, not an attestation.

See [`docs/threat-model.md`](docs/threat-model.md) for the full boundary, the
adversary model, and the three known modelling defects recorded honestly in
`docs/ground_truth.json`.

---

## Sibling project: Tiergate (storage placement)

A second project lives in `tiergate/` — a change-management simulator for
storage that finds savings, then tells you exactly which workloads a tiering
plan would break. Same discipline (evidence on every edge, precision over
recall, synthetic data only), week-1 scaffold complete. See
`tiergate/README.md` and `tiergate/docs/ground_truth.json`.

```bash
bash tiergate/scripts/smoke_test.sh
```

---

## Week 2 progress (zero credits spent so far)

- Extraction contract v1.0 with a strict validator (`ghostkey/contract.py`).
- Rule-based normalisers for GCP bindings and AWS policy documents, plus an
  agents.yaml parser (`ghostkey/normalise.py`). No tokens burned; the Nebius
  backend is wired but only runs with `NEBIUS_API_KEY` set.
- Human confirmation queue for uncertain extractions (`ghostkey/confirm.py`),
  with approve/reject decisions and write-back into the graph.
- 37 unit tests covering the contract, normalisers and queue.

Still to do in week 2: the Token Factory pass for the messy cases the rules
 cannot handle (inherited scope, malformed files), and the Simulate view with
 evidence drill-down. Budget for the model pass: TF $2, GCP ₹0.

The malformed export in `data/exports/broken-export.json` is deliberate. It is
the test case that proves the normaliser rejects a truncated file instead of
inventing the missing half.
