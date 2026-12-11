"""A deterministic synthetic identity estate.

Everything here is invented. No exported IAM file, SCIM dump or agent manifest
from a real tenant is ever read, and nothing in this module authenticates to a
cloud. That is what makes it safe to demo in public and safe to publish metrics
from.

The generator plants three escalation chains and writes their expected outcomes
to ``docs/ground_truth.json``. The expectations are authored below as constants
and hand-counted, not copied out of the engine, so the smoke test is a real test.
"""

from __future__ import annotations

import random
from datetime import date, timedelta

from .model import Graph

SEED = 1337

#: Snapshot date. Every report prints it; nothing here is "live".
AS_OF = date(2026, 12, 7)

DORMANT_DAYS = 90

PROJECTS = ["support", "finance", "security", "platform", "data", "marketing"]

CROWN_SENSITIVITIES = ("pii", "regulated")

REGULATED = [
    "payments-db",
    "ledger-db",
    "keyvault",
    "payment-api",
    "signing-service",
]

PII = [
    "customer-pii-bucket",
    "hr-records-db",
    "kyc-documents-bucket",
    "audit-log-archive",
]

#: (name, kind, sensitivity, description) — 40 resources, 9 of them crown jewels.
RESOURCES = [
    ("payments-db", "db", "regulated", "Card token vault and settled payments"),
    ("ledger-db", "db", "regulated", "Double-entry financial ledger"),
    ("keyvault", "secret", "regulated", "Root signing and encryption keys"),
    ("payment-api", "api", "regulated", "Card authorisation endpoint"),
    ("signing-service", "api", "regulated", "Issues payment instructions"),
    ("customer-pii-bucket", "bucket", "pii", "Exported customer profiles"),
    ("hr-records-db", "db", "pii", "Employee records"),
    ("kyc-documents-bucket", "bucket", "pii", "Identity documents"),
    ("audit-log-archive", "bucket", "pii", "Seven-year audit trail"),
    ("support-tickets-db", "db", "internal", "Support ticket store"),
    ("kb-vector-store", "db", "internal", "Embeddings for the support bot"),
    ("ci-artifacts-bucket", "bucket", "internal", "Build artefacts"),
    ("marketing-site-bucket", "bucket", "public", "Static marketing site"),
    ("logs-bucket", "bucket", "internal", "Application logs"),
    ("feature-flags-api", "api", "internal", "Runtime flags"),
    ("crm-api", "api", "internal", "Customer CRM"),
    ("billing-api", "api", "internal", "Invoicing"),
    ("notification-queue", "queue", "internal", "Outbound mail/SMS"),
    ("metrics-queue", "queue", "internal", "Telemetry buffer"),
    ("img-transform-queue", "queue", "public", "Thumbnail jobs"),
    ("analytics-warehouse", "db", "internal", "Event warehouse"),
    ("session-cache", "db", "internal", "Session state"),
    ("search-index", "db", "internal", "Product search"),
    ("docs-bucket", "bucket", "internal", "Internal documentation"),
    ("backup-staging-bucket", "bucket", "internal", "Restore staging area"),
    ("otel-collector", "api", "internal", "OpenTelemetry collector"),
    ("statuspage-api", "api", "public", "Public status page"),
    ("webhook-dispatcher", "api", "internal", "Outbound webhooks"),
    ("invoice-pdf-bucket", "bucket", "internal", "Rendered invoices"),
    ("partner-sync-db", "db", "internal", "Partner integration state"),
    ("sandbox-bucket", "bucket", "public", "Scratch space"),
    ("tf-state-bucket", "bucket", "internal", "Terraform state"),
    ("config-store", "secret", "internal", "Runtime configuration"),
    ("tls-certs", "secret", "internal", "TLS material"),
    ("email-template-bucket", "bucket", "public", "Email templates"),
    ("report-export-bucket", "bucket", "internal", "Scheduled report exports"),
    ("batch-job-queue", "queue", "internal", "Nightly batch jobs"),
    ("dns-zone", "api", "public", "Authoritative DNS"),
    ("vpn-gateway", "api", "internal", "Site-to-site VPN"),
    ("legacy-ftp-staging", "api", "internal", "Deprecated FTP drop"),
]

TEAMS = ["support", "finance", "security", "platform", "data", "marketing"]

ACTION_VOCAB = [
    "bucket.read",
    "bucket.write",
    "db.read",
    "db.write",
    "secret.read",
    "api.read",
    "api.write",
    "queue.write",
    "admin",
    "*",
]

KIND_WRITE_ACTION = {
    "db": "db.write",
    "bucket": "bucket.write",
    "api": "api.write",
    "secret": "secret.read",
    "queue": "queue.write",
}

KIND_READ_ACTION = {
    "db": "db.read",
    "bucket": "bucket.read",
    "api": "api.read",
    "secret": "secret.read",
    "queue": "api.read",
}

# ---------------------------------------------------------------------------
# Planted chains — the expectations the smoke test asserts against.
# ``hops`` is the number of EDGES on the shortest path, counted by hand.
# ---------------------------------------------------------------------------
PLANTED = [
    {
        "id": "chain-1-support-agent-to-payments",
        "story": (
            "The support agent can call an MCP tool whose manifest hands it a "
            "service account with write access to the payments database."
        ),
        "start": "agent-support-bot",
        "exact": True,
        "expect_reach": {
            "payments-db": {"sensitivity": "regulated", "hops": 5},
            "customer-pii-bucket": {"sensitivity": "pii", "hops": 5},
            "ledger-db": {"sensitivity": "regulated", "hops": 5},
            "keyvault": {"sensitivity": "regulated", "hops": 6},
        },
    },
    {
        "id": "chain-2-ci-token-to-keyvault",
        "story": (
            "A CI token can impersonate the deploy identity, which holds a "
            "wildcard role on the key vault and the signing service."
        ),
        "start": "ci-token-deploy",
        "exact": False,
        "expect_reach": {
            "keyvault": {"sensitivity": "regulated", "hops": 4},
            "signing-service": {"sensitivity": "regulated", "hops": 4},
            "payment-api": {"sensitivity": "regulated", "hops": 4},
        },
    },
    {
        "id": "chain-3-dormant-admin",
        "story": (
            "A backup service account last used 19 months ago still holds admin "
            "on the key vault and delete on the payment API, and has no owner."
        ),
        "start": "sa-legacy-backup",
        "exact": True,
        "expect_reach": {
            "keyvault": {"sensitivity": "regulated", "hops": 3},
            "payment-api": {"sensitivity": "regulated", "hops": 3},
        },
    },
]

EXPECT_Q2_AGENTS = ["agent-billing-assistant", "agent-support-bot"]

EXPECT_Q3_DORMANT = ["sa-legacy-backup", "api-key-partner-sync"]

EXPECT_Q6_UNOWNED = ["sa-legacy-backup", "api-key-partner-sync"]


# ---------------------------------------------------------------------------
def build() -> tuple[Graph, dict]:
    """Build the graph and its ground truth. Deterministic for a given SEED."""
    rng = random.Random(SEED)
    g = Graph()

    _add_resources(g)
    _add_teams(g)
    roles = _add_roles(g, rng)
    _add_handcrafted_identities(g)
    _add_agents_and_tools(g)
    _add_planted_edges(g)
    _add_generated_population(g, rng, roles)
    _add_ownership(g)

    truth = _ground_truth(g)
    return g, truth


# ---------------------------------------------------------------------------
def _evidence_roles(role_name: str, index: int) -> str:
    return f"roles/{role_name}.json#permissions[{index}]"


def _add_resources(g: Graph) -> None:
    for name, kind, sensitivity, description in RESOURCES:
        g.add_node(
            f"res-{name}",
            ["Resource"],
            name=name,
            kind=kind,
            sensitivity=sensitivity,
            internet_facing=kind in {"api", "bucket"} and sensitivity in {"public", "internal"},
            description=description,
            evidence=f"inventory/resources.json#{name}",
        )


def _add_teams(g: Graph) -> None:
    for team in TEAMS:
        g.add_node(
            f"team-{team}",
            ["Team"],
            name=team,
            project=f"project-{team}",
            evidence=f"scim/groups.json#{team}",
        )


def _add_roles(g: Graph, rng: random.Random) -> dict:
    """9 handcrafted roles that carry the story, then 51 filler roles."""

    def role(role_id: str, name: str, scope: str, actions, perms, evidence):
        g.add_node(
            role_id,
            ["Role"],
            name=name,
            actions=actions,
            resource_scope=scope,
            evidence=evidence,
        )
        for i, (action, resource, wildcard) in enumerate(perms):
            perm_id = f"perm-{role_id.split('-', 1)[1]}-{i}"
            g.add_node(
                perm_id,
                ["Permission"],
                name=f"{action}@{resource}",
                action=action,
                wildcard=wildcard,
                evidence=_evidence_roles(name, i),
            )
            g.add_edge(role_id, "GRANTS", perm_id, _evidence_roles(name, i))
            if g.has(f"res-{resource}"):
                g.add_edge(perm_id, "ON", f"res-{resource}", f"roles/{name}.json#permissions[{i}].resource")

    role(
        "role-support-db-writer",
        "support-db-writer",
        "project-support",
        ["db.read", "db.write"],
        [("db.read", "support-tickets-db", False), ("db.write", "payments-db", False)],
        "roles/support-db-writer.json",
    )
    role(
        "role-pii-reader",
        "pii-reader",
        "project-support",
        ["bucket.read"],
        [("bucket.read", "customer-pii-bucket", False)],
        "roles/pii-reader.json",
    )
    role(
        "role-billing-ledger-writer",
        "billing-ledger-writer",
        "project-finance",
        ["db.write", "api.read"],
        [("db.write", "ledger-db", False), ("api.read", "billing-api", False)],
        "roles/billing-ledger-writer.json",
    )
    role(
        "role-keyvault-reader",
        "keyvault-reader",
        "project-security",
        ["secret.read"],
        [("secret.read", "keyvault", False)],
        "roles/keyvault-reader.json",
    )
    role(
        "role-deployer-admin",
        "deployer-admin",
        "*",
        ["*", "admin"],
        [
            ("*", "keyvault", True),
            ("*", "signing-service", True),
            ("*", "payment-api", True),
            ("admin", "ci-artifacts-bucket", False),
        ],
        "roles/deployer-admin.json",
    )
    role(
        "role-legacy-admin",
        "legacy-admin",
        "*",
        ["admin", "delete"],
        [("admin", "keyvault", True), ("delete", "payment-api", True)],
        "roles/legacy-admin.json",
    )
    role(
        "role-kb-reader",
        "kb-reader",
        "project-support",
        ["db.read"],
        [("db.read", "kb-vector-store", False)],
        "roles/kb-reader.json",
    )
    role(
        "role-partner-sync",
        "partner-sync",
        "*",
        ["api.write"],
        [("api.write", "partner-sync-db", False)],
        "roles/partner-sync.json",
    )
    role(
        "role-analytics-wildcard",
        "analytics-wildcard",
        "*",
        ["*"],
        [("*", "analytics-warehouse", True)],
        "roles/analytics-wildcard.json",
    )

    non_crown = [r for r in RESOURCES if r[2] not in CROWN_SENSITIVITIES]
    crown = [r for r in RESOURCES if r[2] in CROWN_SENSITIVITIES]

    generated = []
    for i in range(51):
        role_id = f"role-gen-{i:03d}"
        name = f"gen-{i:03d}"
        scope = f"project-{PROJECTS[i % len(PROJECTS)]}"
        # The first five generated roles are wildcard-on-scope roles: the boring
        # class of finding that causes most incidents.
        wildcard_role = i < 5
        actions, perms = [], []
        for j in range(rng.randint(1, 3)):
            resource = rng.choice(non_crown)
            if wildcard_role and j == 0:
                action, wildcard = "*", True
            elif rng.random() < 0.40:
                # Most machine identities are read-only. The minority that write
                # are what the audit is actually about.
                action = KIND_WRITE_ACTION.get(resource[1], "api.read")
                wildcard = False
            else:
                action = KIND_READ_ACTION.get(resource[1], "api.read")
                wildcard = False
            actions.append(action)
            perms.append((action, resource[0], wildcard))

        g.add_node(
            role_id,
            ["Role"],
            name=name,
            actions=sorted(set(actions)),
            resource_scope="*" if wildcard_role else scope,
            synthetic=True,
            evidence=f"estate/generated.json#roles/{name}",
        )
        for j, (action, resource, wildcard) in enumerate(perms):
            perm_id = f"perm-gen-{i:03d}-{j}"
            ev = f"estate/generated.json#roles/{name}/permissions[{j}]"
            g.add_node(
                perm_id,
                ["Permission"],
                name=f"{action}@{resource}",
                action=action,
                wildcard=wildcard,
                evidence=ev,
            )
            g.add_edge(role_id, "GRANTS", perm_id, ev)
            g.add_edge(perm_id, "ON", f"res-{resource}", f"{ev}.resource")
        generated.append(role_id)

    # Exactly two filler roles touch a crown jewel. Real estates hold a small
    # number of crown-granting roles; injecting into all 51 would make the
    # headline number meaningless.
    for role_id in rng.sample(generated[5:], k=2):
        resource = rng.choice(crown)
        action = KIND_WRITE_ACTION.get(resource[1], "api.read")
        role_name = g.node(role_id).get("name")
        perm_id = f"perm-{role_id.split('-', 1)[1]}-crown"
        ev = f"estate/generated.json#roles/{role_name}/permissions[crown]"
        g.add_node(
            perm_id,
            ["Permission"],
            name=f"{action}@{resource[0]}",
            action=action,
            wildcard=False,
            evidence=ev,
        )
        g.add_edge(role_id, "GRANTS", perm_id, ev)
        g.add_edge(perm_id, "ON", f"res-{resource[0]}", f"{ev}.resource")

    return {"generated": generated, "wildcard": generated[:5]}


def _add_handcrafted_identities(g: Graph) -> None:
    def identity(node_id, kind, last_used, evidence, **extra):
        g.add_node(
            node_id,
            ["Identity"],
            name=node_id,
            kind=kind,
            last_used=last_used,
            trusted_input=True,
            synthetic=True,
            evidence=evidence,
            **extra,
        )

    identity("sa-support-bot", "service_account", "2026-11-28", "inventory/service-accounts.json#sa-support-bot")
    identity("sa-billing-bot", "service_account", "2026-11-30", "inventory/service-accounts.json#sa-billing-bot")
    identity("sa-keyvault-reader", "service_account", "2026-12-01", "inventory/service-accounts.json#sa-keyvault-reader")
    identity("sa-kb-reader", "service_account", "2026-10-02", "inventory/service-accounts.json#sa-kb-reader")
    identity("ci-token-deploy", "ci_token", "2026-12-04", "ci/tokens.json#deploy")
    identity("sa-deployer", "service_account", "2026-12-05", "inventory/service-accounts.json#sa-deployer")
    identity("sa-legacy-backup", "service_account", None, "inventory/service-accounts.json#sa-legacy-backup")
    identity("api-key-partner-sync", "api_key", "2025-06-11", "keys/api-keys.json#partner-sync")
    identity("oauth-app-analytics", "oauth_app", "2026-11-20", "oauth/apps.json#analytics")


def _add_agents_and_tools(g: Graph) -> None:
    def tool(tool_id, name, mcp=True, manifest=None):
        g.add_node(
            tool_id,
            ["Tool"],
            name=name,
            manifest=manifest or f"agents/manifests/{name}.json",
            mcp=mcp,
            evidence=f"agents/manifests/{name}.json#name",
        )

    def agent(node_id, name, model, framework, autonomy, inputs, trusted, manifest):
        g.add_node(
            node_id,
            ["Identity", "Agent"],
            name=name,
            kind="agent",
            model=model,
            framework=framework,
            autonomy=autonomy,
            inputs=inputs,
            trusted_input=trusted,
            last_used="2026-12-06",
            synthetic=True,
            evidence=f"agents/{manifest}",
        )

    agent(
        "agent-support-bot",
        "agent-support-bot",
        "claude-sonnet",
        "langgraph",
        "act",
        ["customer_email"],
        False,
        "support-bot.json",
    )
    agent(
        "agent-billing-assistant",
        "agent-billing-assistant",
        "claude-sonnet",
        "langgraph",
        "write",
        ["vendor_invoice_pdf"],
        False,
        "billing-assistant.json",
    )
    agent(
        "agent-kb-search",
        "agent-kb-search",
        "llama-3.3-70b",
        "custom",
        "read",
        ["user_query"],
        True,
        "kb-search.json",
    )

    tool("tool-crm-lookup", "crm_lookup", True, "agents/manifests/crm-lookup.json")
    tool("tool-billing-api", "billing_api", True, "agents/manifests/billing-api.json")
    tool("tool-kb-search", "kb_search", True, "agents/manifests/kb-search.json")


def _add_planted_edges(g: Graph) -> None:
    # The agent-to-tool edges, and the tool-to-identity hops the manifest hides.
    for i, (agent_id, tool_id) in enumerate(
        [
            ("agent-support-bot", "tool-crm-lookup"),
            ("agent-support-bot", "tool-billing-api"),
            ("agent-support-bot", "tool-kb-search"),
            ("agent-billing-assistant", "tool-billing-api"),
            ("agent-kb-search", "tool-kb-search"),
        ]
    ):
        g.add_edge(
            agent_id,
            "CAN_CALL",
            tool_id,
            f"agents/{agent_id.split('-', 1)[1]}.json#tools[{i}]",
        )

    for tool_id, ident, idx in [
        ("tool-crm-lookup", "sa-support-bot", 0),
        ("tool-billing-api", "sa-billing-bot", 0),
        ("tool-kb-search", "sa-kb-reader", 0),
    ]:
        g.add_edge(
            tool_id,
            "HOLDS",
            ident,
            f"agents/manifests/{g.node(tool_id).name.replace('_', '-')}.json#tools[{idx}].holds_identity",
        )

    for i, (ident, role) in enumerate(
        [
            ("sa-support-bot", "role-support-db-writer"),
            ("sa-support-bot", "role-pii-reader"),
            ("sa-billing-bot", "role-billing-ledger-writer"),
            ("sa-keyvault-reader", "role-keyvault-reader"),
            ("sa-kb-reader", "role-kb-reader"),
            ("sa-deployer", "role-deployer-admin"),
            ("sa-legacy-backup", "role-legacy-admin"),
            ("api-key-partner-sync", "role-partner-sync"),
            ("oauth-app-analytics", "role-analytics-wildcard"),
        ]
    ):
        g.add_edge(ident, "HAS_ROLE", role, f"iam/{ident}.json#bindings[{i}]")

    for ident, target in [
        ("sa-support-bot", "sa-keyvault-reader"),
        ("ci-token-deploy", "sa-deployer"),
    ]:
        g.add_edge(
            ident,
            "CAN_ASSUME",
            target,
            f"iam/{ident}.json#impersonation[0]",
        )

    # Key vault reach: encryption keys are resources too.
    g.add_edge("res-payments-db", "ENCRYPTED_WITH", "res-keyvault", "inventory/resources.json#payments-db.encryption_key")
    g.add_edge("res-ledger-db", "ENCRYPTED_WITH", "res-keyvault", "inventory/resources.json#ledger-db.encryption_key")
    g.add_edge("res-customer-pii-bucket", "ENCRYPTED_WITH", "res-keyvault", "inventory/resources.json#customer-pii-bucket.kms_key")


def _add_generated_population(g: Graph, rng: random.Random, roles: dict) -> None:
    """288 filler identities + 12 filler tools + 9 filler agents.

    Deliberately spread out: most identities reach nothing sensitive, a minority
    do, and a handful are dormant and unowned. Real estates look like this.
    """
    kinds = ["service_account", "api_key", "ci_token", "oauth_app", "human"]
    gen_ids = []
    for i in range(279):
        kind = kinds[i % len(kinds)]
        node_id = f"gen-{kind}-{i:03d}"
        if rng.random() < 0.08:
            last_used = None  # never used, or no telemetry: both are findings
        elif rng.random() < 0.12:
            last_used = (AS_OF - timedelta(days=rng.randint(150, 900))).isoformat()
        else:
            last_used = (AS_OF - timedelta(days=rng.randint(0, 75))).isoformat()
        team = TEAMS[rng.randrange(len(TEAMS))]
        g.add_node(
            node_id,
            ["Identity"],
            name=node_id,
            kind=kind,
            last_used=last_used,
            trusted_input=True,
            owner=team,
            synthetic=True,
            evidence=f"estate/generated.json#identities/{node_id}",
        )
        gen_ids.append(node_id)

        for j in range(rng.choice([0, 1, 1, 2, 2, 3])):
            role_id = roles["generated"][rng.randrange(len(roles["generated"]))]
            ev = f"estate/generated.json#identities/{node_id}/bindings[{j}]"
            g.add_edge(node_id, "HAS_ROLE", role_id, ev)

    # A few identities are deliberately left out of the HAS_ROLE lottery above:
    # give the wildcard roles to unowned keys, which is the finding that matters.
    unowned = gen_ids[:14]
    for i, node_id in enumerate(unowned):
        role_id = roles["wildcard"][i % len(roles["wildcard"])]
        g.node(node_id).props["owner"] = None
        g.add_edge(
            node_id,
            "HAS_ROLE",
            role_id,
            f"estate/generated.json#identities/{node_id}/bindings[wildcard]",
        )

    # Filler tools and agents, so the agent inventory is not just three nodes.
    for i in range(9):
        tool_id = f"tool-gen-{i:03d}"
        agent_id = f"gen-agent-{i:03d}"
        g.add_node(
            tool_id,
            ["Tool"],
            name=f"gen_tool_{i:03d}",
            manifest=f"agents/manifests/gen-tool-{i:03d}.json",
            mcp=True,
            evidence=f"agents/manifests/gen-tool-{i:03d}.json#name",
        )
        holder = gen_ids[rng.randrange(len(gen_ids))]
        g.add_node(
            agent_id,
            ["Identity", "Agent"],
            name=agent_id,
            kind="agent",
            model="llama-3.3-70b",
            framework="custom",
            autonomy=rng.choice(["read", "act", "write"]),
            inputs=[rng.choice(["user_query", "web_page", "email_body", "vendor_pdf"])],
            trusted_input=i >= 3,
            last_used="2026-12-05",
            synthetic=True,
            evidence=f"agents/gen-agent-{i:03d}.json#name",
        )
        g.add_edge(agent_id, "CAN_CALL", tool_id, f"agents/gen-agent-{i:03d}.json#tools[0]")
        g.add_edge(tool_id, "HOLDS", holder, f"agents/manifests/gen-tool-{i:03d}.json#tools[0].holds_identity")


def _add_ownership(g: Graph) -> None:
    for ident in g.by_label("Identity"):
        team = ident.get("owner")
        if not team:
            continue
        g.add_edge(
            ident.id,
            "OWNS",
            f"team-{team}",
            f"scim/users.json#{ident.id}.owner",
        )


# ---------------------------------------------------------------------------
def _ground_truth(g: Graph) -> dict:
    counts = g.counts()
    regulated = [r for r in REGULATED]
    pii = [r for r in PII]
    return {
        "contract_version": "1.0",
        "generated_by": "ghostkey.estate",
        "seed": SEED,
        "as_of": AS_OF.isoformat(),
        "dormant_days": DORMANT_DAYS,
        "estate": {
            "identities": counts["by_label"].get("Identity", 0),
            "agents": counts["by_label"].get("Agent", 0),
            "roles": counts["by_label"].get("Role", 0),
            "resources": counts["by_label"].get("Resource", 0),
            "tools": counts["by_label"].get("Tool", 0),
            "teams": counts["by_label"].get("Team", 0),
            "edges": counts["edges"],
            "by_rel": counts["by_rel"],
        },
        "crown_jewels": {
            "total": len(regulated) + len(pii),
            "regulated": regulated,
            "pii": pii,
        },
        "planted_chains": PLANTED,
        "expected_findings": {
            "q2_injection_agents": EXPECT_Q2_AGENTS,
            "q3_dormant_privileged": EXPECT_Q3_DORMANT,
            "q6_unowned": EXPECT_Q6_UNOWNED,
        },
        "invariants": {
            "max_hops": 6,
            "evidence_on_every_edge": True,
            "path_precision_target": "100%",
        },
        "known_defects": [
            "Any identity holding a wildcard role reaches every resource that role touches; the estate cannot distinguish read-only wildcards.",
            "CAN_ASSUME is modelled as unconditional: no MFA, session-length or approval gate is captured.",
            "Q3 uses direct HAS_ROLE bindings only, so a dormant identity that reaches privilege through CAN_ASSUME is not reported by Q3.",
        ],
    }
