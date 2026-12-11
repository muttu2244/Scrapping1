#!/usr/bin/env python
"""Generate pendingTasksForSecurityProject.pdf from the Ghostkey pending-work list."""

from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    ListFlowable,
    ListItem,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

OUT = Path("pendingTasksForSecurityProject.pdf")

NAVY = colors.HexColor("#1f3864")
GREY = colors.HexColor("#595959")
LIGHT = colors.HexColor("#ddebf7")


def build():
    doc = SimpleDocTemplate(
        str(OUT),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title="Pending Tasks - Ghostkey Security Project",
        author="Ghostkey",
    )

    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Heading1"], textColor=NAVY, spaceAfter=6, spaceBefore=10)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], textColor=NAVY, spaceAfter=4, spaceBefore=10)
    h3 = ParagraphStyle("h3", parent=styles["Heading3"], textColor=GREY, spaceAfter=2, spaceBefore=8)
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=10, leading=13, spaceAfter=6)
    small = ParagraphStyle("small", parent=styles["BodyText"], fontSize=8.5, leading=10.5, textColor=GREY)
    bullet = ParagraphStyle("bullet", parent=body, leftIndent=14, bulletIndent=4, spaceAfter=3)

    story = []

    story.append(Paragraph("Pending Tasks for the Ghostkey Security Project", h1))
    story.append(Paragraph("Non-human identity reachability graph - week 1 complete, weeks 2-6 and adjacent projects pending", small))
    story.append(Spacer(1, 0.3 * cm))

    story.append(Paragraph(
        "Ghostkey is an audit and simulation tool that maps every non-human identity "
        "(service accounts, API keys, CI tokens, OAuth apps and AI agents) and answers "
        "the only question that matters when one is stolen: what can it actually reach, "
        "by what path, with file-level evidence on every hop. Week 1 of the build is "
        "complete and verified (48 smoke checks + 37 unit tests, all passing, zero "
        "credits spent). This document lists everything still pending, split by whether "
        "it costs credits/tokens or not.", body))

    story.append(Paragraph("Verified baseline (week 1)", h2))
    story.append(Paragraph(
        "300 identities, 12 agents, 60 roles, 40 resources, 12 tools, 965 edges. "
        "Headline: one token reaches 4 of 9 crown jewels in 5 hops. 22 of 300 identities "
        "reach a crown jewel; 4 agents reachable from untrusted input can write; 42 "
        "privileged identities are unused for 90+ days; 18 are unowned with wildcard "
        "scope. Path precision is 100 percent - every hop carries a citation.", body))

    # --- credit-costing section ---
    story.append(Paragraph("A. Tasks that cost credits or tokens", h2))
    story.append(Paragraph(
        "These need your explicit go-ahead. None of them can be done for free; "
        "each is listed with its cost and why it is blocked.", body))

    cost_rows = [
        ["#", "Task", "Cost", "Blocker"],
        ["1", "Token Factory pass for messy cases the rule-based normaliser cannot handle "
              "(inherited scope, truncated export, agent manifests)", "Nebius TF $2", "Needs NEBIUS_API_KEY; backend wired but never called"],
        ["2", "Narrative generation - plain-English attack paths for executives (Job B)",
         "Nebius TF $1-2", "Same dependency as task 1"],
        ["3", "Hosting the Simulate view on Cloud Run + BigQuery + GCS", "GCP Rs 400-1250 / month",
         "Needs a GCP project and a deploy authorisation"],
        ["4", "Neo4j Pro for the demo recording week", "Neo4j $4",
         "Only needed at the end; Free tier covers the build"],
        ["5", "AuraDB verification of the Cypher files", "$0 on Free tier",
         "Needs you to create a free AuraDB account and paste credentials into .env"],
    ]
    t = Table(cost_rows, colWidths=[0.8 * cm, 8.6 * cm, 3.0 * cm, 4.6 * cm], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#bfbfbf")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(t)

    story.append(Paragraph("Recommended order for the credit spending", h3))
    story.append(Paragraph(
        "1. You create a free AuraDB account (no card) and paste NEO4J_URI / "
        "NEO4J_PASSWORD into .env. I run load_graph.py --neo4j and prove the Cypher "
        "matches the Python. Cost: $0. 2. Decide on the Nebius key. If yes, I run the "
        "Token Factory pass and we measure whether the LLM adds anything the rules "
        "missed; if it does not, we cut it and say so - that is the cut-list honesty. "
        "3. Host only after the demo is recorded.", body))

    # --- zero-cost section ---
    story.append(Paragraph("B. Zero-cost tasks not yet built (I can do any of these now)", h2))
    story.append(Paragraph(
        "These need no credits, no tokens and no external accounts. They are the "
        "remaining engineering work for Ghostkey and the two adjacent projects.", body))

    zero_rows = [
        ["#", "Task", "Project", "Notes"],
        ["6", "Weeks 3-6 of the Ghostkey blueprint: findings suite (Q3, Q6 severity model), "
              "snapshot diffing in BigQuery, report PDF, auth, audit log, hardening, demo recording",
         "Ghostkey", "All code-side; spend only happens at deploy time"],
        ["7", "Sensitivity classifier (Job C): public / internal / pii / regulated from names and "
              "comments, with human override", "Ghostkey", "Rule-based plus a small prompt; can be stubbed locally"],
        ["8", "Snapshot diffing: 'sa-reporting gained payments access on 14 March'", "Ghostkey",
         "BigQuery DDL already in the blueprint; needs code"],
        ["9", "Week-1 scaffolds for Tiergate (storage placement) and Blackout (DR blast radius)",
         "Tiergate / Blackout", "Same pattern as Ghostkey; blueprints already written"],
        ["10", "A real (non-minimal) agents.yaml parser", "Ghostkey", "Optional PyYAML dependency"],
        ["11", "Portfolio packaging: case study and one-page offer", "Ghostkey",
         "docs/case-study.md and docs/one-page-offer.md"],
        ["12", "Threat model is done; remaining is a publishable README numbers refresh", "Ghostkey",
         "Already in repo, only needs final headline numbers"],
    ]
    t2 = Table(zero_rows, colWidths=[0.8 * cm, 9.2 * cm, 3.0 * cm, 4.0 * cm], repeatRows=1)
    t2.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#bfbfbf")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(t2)

    story.append(Paragraph("C. The single biggest blockers on the critical path", h2))
    story.append(ListFlowable([
        ListItem(Paragraph("AuraDB credentials (task 5) - without them the Cypher is unverified against a real graph.", bullet)),
        ListItem(Paragraph("Your decision on the Nebius key (tasks 1-2) - the normaliser's LLM path is wired but never called.", bullet)),
    ], bulletType="bullet", start="circle"))

    story.append(Paragraph("D. Adjacent projects (blueprints exist, not yet built)", h2))
    story.append(Paragraph(
        "Tiergate (storage placement and data-dependency intelligence) and Blackout "
        "(disaster-recovery blast-radius simulator) both have complete blueprints "
        "(docs in the Freebuff artifact store). They share roughly 40 percent of "
        "Ghostkey's engine, so they should be built after Ghostkey's demo is recorded, "
        "not before. SupplyShield (supply-chain risk) was abandoned and its blueprint "
        "is obsolete.", body))

    story.append(Spacer(1, 0.4 * cm))
    story.append(Paragraph(
        "Generated from the Ghostkey build state. Smoke test: 48 checks + 37 unit "
        "tests, all passing. No credits spent.", small))

    doc.build(story)
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    build()
