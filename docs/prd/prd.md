---
id: "ontology-knowledge-capture"
kind: "prd"
schema: "prd-forge/prd-root@1"
title: "Ontology Knowledge Capture PRD"
status: "draft"
updated: "2026-12-20"
domain: "Enterprise data semantics"
product: "Ontology Knowledge Capture (ONKC)"
slug: "ontology-knowledge-capture"
version: "0.3.0"
owner: "Rick Hightower, product sponsor"
stakeholders: ["Data engineering", "Domain stewardship", "Agent-enabled analytics"]
created: "2026-12-18"
golden_thread: "J-001"
summary: {"problem": "Valid queries can answer the wrong business question.", "users": "Data engineers, domain stewards and agent-enabled analysts.", "why_now": "Agent and cross-platform use require approved, portable meaning.", "bet": "Project evidence can become approved definitions people and agents can inspect and use.", "measure": "Pass 100% of critical synthetic enrollment fixtures with source-traceable approved rules."}
links: {"parent": null, "children": [{"id": "ontology-knowledge-capture-problem-opportunity", "kind": "problem-opportunity", "path": "./01-problem-opportunity.md", "title": "Problem and opportunity", "section": 1, "order": 10, "status": "draft"}, {"id": "ontology-knowledge-capture-customer-market", "kind": "customer-market", "path": "./02-customer-market.md", "title": "Customer and alternatives", "section": 2, "order": 20, "status": "draft"}, {"id": "ontology-knowledge-capture-objectives-metrics", "kind": "objectives-metrics", "path": "./03-objectives-metrics.md", "title": "Objectives and metrics", "section": 3, "order": 30, "status": "draft"}, {"id": "ontology-knowledge-capture-personas", "kind": "personas", "path": "./04-personas.md", "title": "Personas", "section": 4, "order": 40, "status": "draft"}, {"id": "ontology-knowledge-capture-journeys", "kind": "journeys", "path": "./05-user-journeys.md", "title": "Golden journey", "section": 5, "order": 50, "status": "draft"}, {"id": "ontology-knowledge-capture-scenarios", "kind": "scenarios", "path": "./06-scenarios.md", "title": "Scenarios and lifecycle", "section": 5, "order": 60, "status": "draft"}, {"id": "ontology-knowledge-capture-scope", "kind": "scope", "path": "./07-scope.md", "title": "Pilot scope", "section": 6, "order": 70, "status": "draft"}, {"id": "ontology-knowledge-capture-functional-requirements", "kind": "functional-requirements", "path": "./08-functional-requirements.md", "title": "Functional requirements", "section": 7, "order": 80, "status": "draft"}, {"id": "ontology-knowledge-capture-wireframes", "kind": "wireframes", "path": "./08-wireframes.md", "title": "Ontology Markdown preview", "section": 7, "order": 85, "status": "draft"}, {"id": "ontology-knowledge-capture-nonfunctional-requirements", "kind": "nonfunctional-requirements", "path": "./09-nonfunctional-requirements.md", "title": "Nonfunctional requirements", "section": 8, "order": 90, "status": "draft"}, {"id": "ontology-knowledge-capture-constraints", "kind": "constraints", "path": "./10-constraints.md", "title": "Constraints", "section": 9, "order": 100, "status": "draft"}, {"id": "ontology-knowledge-capture-decision-rights", "kind": "decision-rights", "path": "./11-decision-rights.md", "title": "Decision rights", "section": 10, "order": 110, "status": "draft"}, {"id": "ontology-knowledge-capture-assumptions-risks-dependencies", "kind": "assumptions-risks-dependencies", "path": "./12-assumptions-risks-dependencies.md", "title": "Assumptions, risks and dependencies", "section": 11, "order": 120, "status": "draft"}, {"id": "ontology-knowledge-capture-open-questions", "kind": "open-questions", "path": "./13-open-questions.md", "title": "Open questions", "section": 12, "order": 130, "status": "draft"}, {"id": "ontology-knowledge-capture-release-plan", "kind": "release-plan", "path": "./14-release-plan.md", "title": "Phased release plan", "section": 13, "order": 140, "status": "draft"}, {"id": "ontology-knowledge-capture-roadmap", "kind": "roadmap", "path": "./18-roadmap.md", "title": "Roadmap", "section": 13, "order": 145, "status": "draft"}, {"id": "ontology-knowledge-capture-glossary", "kind": "glossary", "path": "./15-glossary.md", "title": "Glossary", "section": 14, "order": 150, "status": "draft"}, {"id": "ontology-knowledge-capture-change-log", "kind": "change-log", "path": "./16-change-log.md", "title": "Change log", "section": 15, "order": 160, "status": "draft"}]}
---

# Ontology Knowledge Capture (ONKC)

## TL;DR

- Deliver a **universal OKF plugin** that turns documented project evidence into reviewed, durable business meaning.
- Pilot two evidence sources (DEKC and PKC), one ontology, claims pinned to source revisions, approval at an exact digest, approved agent lookup, a roster regression, generated Mermaid, and RDF Turtle, OWL declaration and SHACL exports with receipts.
- Add PRD Forge and SAC evidence and the Apache Ossie export next, then import and external discovery. Leave data permissions and execution to the existing platform.

See the [golden journey](./05-user-journeys.md), [phase gates](./14-release-plan.md), [annotated ontology diagrams](./appendix/ontology-diagrams.md), [candidate ADRs](./appendix/candidate-adrs.md), and [engineering readiness](./appendix/engineering-review.md).

## REL-001 implementation handoff

Use the [enrollment contract and twelve acceptance cases](appendix/rel-001-contract.md), then the [dependency plan, offline commands and four worker tickets](appendix/rel-001-plan.md). Start with ticket A, the contract and fixture lock due December 29, 2026. The synthetic pilot targets January 15, 2027. The exact Spillwave namespace literal remains an owner decision.

This revision is a planning draft. Review of the specification, a worker claim and steward approval of an ontology snapshot are separate events.

<!-- prd-forge:details -->

## Details

What an approver needs from every section, then each field of this document.

### Scope

**In scope:**

- IN-001: Capture cited evidence from the two pilot source families (C-005)
- IN-002: Review, approve, reject or return one synthetic enrollment ontology, with diagrams and aliases
- IN-003: Resolve scoped rules by purpose and date, and compare rosters beyond the total
- IN-004: Share the approved ontology in standard formats, each with a record of what was lost

**Out of scope:**

- OUT-001: Importing outside ontologies and machine-proposed definitions
- OUT-002: Evidence from requirement and architecture sources
- OUT-003: Handing metrics to analytics tools
- OUT-004: Automatic inference of new facts and newer draft standards
- OUT-005: Previewing the effect of a rule change

### Sections

| Section | Title | Status | Grade | Blocking |
| --- | --- | --- | --- | --- |
| 1 | Problem and opportunity | draft | — | — |
| 2 | Customer and alternatives | draft | — | — |
| 3 | Objectives and metrics | draft | — | — |
| 4 | Personas | draft | — | — |
| 5 | Golden journey | draft | — | — |
| 5 | Scenarios and lifecycle | draft | — | — |
| 6 | Pilot scope | draft | — | — |
| 7 | Functional requirements | draft | — | — |
| 7 | Ontology Markdown preview | draft | — | — |
| 8 | Nonfunctional requirements | draft | — | — |
| 9 | Constraints | draft | — | — |
| 10 | Decision rights | draft | — | — |
| 11 | Assumptions, risks and dependencies | draft | — | — |
| 12 | Open questions | draft | — | — |
| 13 | Phased release plan | draft | — | — |
| 13 | Roadmap | draft | — | — |
| 14 | Glossary | draft | — | — |
| 15 | Change log | draft | — | — |

### Undecided

- Q-002: Which maintained format versions and supported subsets will be pinned for each adapter? Decider: Plugin maintainer. By: 2026-12-29.
- Q-003: Who owns the first non-synthetic pilot, if approved, and what sources can be used? Decider: Rick Hightower. By: 2027-01-08.
- Q-004: What is the baseline resolution success and review time on representative tasks without ONKC? Decider: Pilot lead. By: 2027-01-08.
- Q-008: Which Apache Ossie spec commit will REL-002 pin? Decider: Plugin maintainer. By: 2027-01-15.
- Q-011: What literal HTTPS base, including the trailing delimiter, should the non-resolving Spillwave pilot use? Decider: Rick Hightower. By: 2026-12-22.

### Blocking defects

None.

**Version:** 0.3.0

**Owner:** Rick Hightower, product sponsor

**Stakeholders:**

- Data engineering
- Domain stewardship
- Agent-enabled analytics

**Created:** 2026-12-18

**Golden thread:** J-001

**Summary:**

- **Problem:** Valid queries can answer the wrong business question.
- **Users:** Data engineers, domain stewards and agent-enabled analysts.
- **Why now:** Agent and cross-platform use require approved, portable meaning.
- **Bet:** Project evidence can become approved definitions people and agents can inspect and use.
- **Measure:** Pass 100% of critical synthetic enrollment fixtures with source-traceable approved rules.

<!-- /prd-forge:details -->
