# Ghostkey — Threat model and scope boundary

Written before the code, because a security tool that cannot state its own
boundary is a liability. This file is the thing a reviewer reads first.

## What Ghostkey is

An **audit and simulation** tool. It consumes *exports* — IAM policy JSON, SCIM
inventories, agent manifests — models them as a graph, and answers one question:
**if this identity were stolen, what could it reach, by what path, and on whose
authority?**

## What Ghostkey is not

| Not this | Why it matters |
|---|---|
| **Not a prompt-injection fix.** | It shows which agents *would* matter if injected. Preventing injection is unsolved and out of scope. |
| **Not runtime detection or blocking.** | No telemetry, no agents, no proxy, no live blocking. Snapshots only. |
| **Not a vulnerability scanner.** | A CVE with no reachable path is noise. Ghostkey reports reach, not CVEs. |
| **Not a compliance certification.** | It produces evidence, not an attestation. Never claim SOC 2 / ISO 27001 coverage from this output. |
| **Not a live-cloud connector.** | No credentials, no API calls to a tenant, no scanning. |

## Trust boundary

```
  tenant exports  ──►  [ Ghostkey ]  ──►  findings + paths
   (files only)          read-only
```

- **Inbound:** files only. JSON, YAML, CSV. No network callback to the source
  tenant, no SDK, no assumed role.
- **Outbound:** a report. No writes back to the source tenant.
- **Credentials held by Ghostkey:** none for the audited estate. Neo4j and
  Nebius keys only, in the secret store, never in the repo.
- **Consequence:** Ghostkey has no blast radius of its own. That is a deliberate
  product property, not an accident — an audit tool that needs admin rights to
  the thing it audits will not get past procurement.

## Data handling

- The public demo runs on a **generated** estate (`ghostkey/estate.py`, seed
  1337). No real tenant export is ever read, which is why the numbers can be
  published.
- A real engagement would hold customer policy files. Those are confidential by
  default: encrypted bucket, short retention, no model calls without an explicit
  data-processing agreement, and **no raw file content in prompts** beyond the
  fields the contract requires.
- Reports carry the **snapshot timestamp**. A reachability map without a date is
  a claim about the past presented as the present.

## Adversary model

The adversary is assumed to have obtained **one** credential: a leaked API key, a
stolen CI token, a prompt-injected agent, a departed contractor's OAuth app.
They are assumed to be able to move along any modelled edge. They are **not**
assumed to have code execution on the host, physical access, or a zero-day.

What the model deliberately ignores:

- MFA state, session lifetime, conditional-access policy
- Approval gates, break-glass procedures, ticket requirements
- Network segmentation (reachability here is *authorisation*, not packets)
- Whether a permission is actually exercised (that is Q3's proxy, not proof)

Each of these can only make a real attack **harder** than the graph suggests.
That direction of error is chosen on purpose: false alarms are cheaper to argue
about than missed paths, but every report still carries the caveat.

## Known modelling defects

Recorded in `docs/ground_truth.json` under `known_defects`, and repeated here:

1. A wildcard role reaches every resource it touches; read-only wildcards are
   indistinguishable from write wildcards at the graph level.
2. `CAN_ASSUME` is unconditional — no MFA, session length or approval gate.
3. Q3 inspects direct `HAS_ROLE` bindings only, so privilege reached through
   `CAN_ASSUME` is not counted as dormant-but-privileged.

## Precision requirement

**100% of flagged paths must be real.** A security tool that cries wolf is worse
than no tool, because it teaches the reviewer to skim. Every hop carries a
file-level citation (`iam/support-bot.json#bindings[2]`), and the loader refuses
to write an edge without one. Ambiguity goes to `uncertain`, never to a guess.

## What this means for a client

> "Non-human identity audit, two weeks, read-only exports only: a reachability
> map, the top 20 escalation paths with evidence, a dormant-key register, and a
> fix order."

No agent deployment, no network access, no production change. That is what makes
the offer sellable to a security team that has already said no to three
platforms this quarter.
