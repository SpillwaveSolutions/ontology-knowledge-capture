---
id: "ontology-knowledge-capture-release-plan"
kind: "release-plan"
schema: "prd-forge/release-plan@1"
title: "Phased release plan"
status: "draft"
updated: "2026-12-20"
domain: "Enterprise data semantics"
section: 13
order: 140
releases: [{"id": "REL-001", "name": "Foundation and one complete enrollment loop", "outcomes": ["Ingest DEKC and PKC fixtures with pinned claims, draft and approve the enrollment ontology at an exact digest, resolve scoped rules, generate Mermaid, and export Turtle with SKOS, OWL declarations and SHACL, each with a receipt, on the agreed host matrix."], "requirements": ["FR-001", "FR-002", "FR-003", "FR-004", "FR-005", "FR-006", "FR-008", "FR-010", "FR-012", "FR-013"], "exit_criteria": ["All offline enrollment cases pass, including clarify, expired-rule and no-match; two same-count rosters fail equality; fresh-host receipts produced on all three hosts.", "Turtle reparses in two independent parsers with matching canonical N-Quads; SHACL validates the fixtures; Protégé opens the OWL file; every export has a receipt and no scoped rule appears as an OWL axiom."], "objectives": ["O-001", "O-002"], "journey_stages": ["ST-001", "ST-002", "ST-003", "ST-004"]}, {"id": "REL-002", "name": "More evidence and analytics interchange", "outcomes": ["Add PRD Forge and SAC evidence, export a pinned Apache Ossie Layer 1 profile, add a second SHACL engine and an OWL quality report, and carry full provenance in RDF."], "requirements": ["FR-007"], "exit_criteria": ["Four source families pass the REL-001 fixtures; the Ossie export validates against its pinned spec commit and survives a dbt round trip; unsupported constructs are reported."], "objectives": ["O-001", "O-002"]}, {"id": "REL-003", "name": "Discovery and governed operations", "outcomes": ["Import RDF, OWL, SKOS and Ossie, including external discovery proposals, as candidates only; add change impact and lifecycle workflows; exercise a second synthetic domain."], "requirements": ["FR-009", "FR-011"], "exit_criteria": ["Repeated import is idempotent; conflict and unauthorized inputs do not affect approved queries; second domain passes"], "objectives": ["O-001", "O-002"]}, {"id": "REL-004", "name": "Enterprise integrations", "outcomes": ["Evaluate optional catalog links and richer host delivery; keep source platform access enforcement"], "requirements": [], "exit_criteria": ["Governed connector and sharing scope approved separately; no requirement to replace the data catalog"], "objectives": ["O-001", "O-002"]}]
roadmap_link: "./18-roadmap.md"
links: {"parent": {"id": "ontology-knowledge-capture", "kind": "prd", "path": "./prd.md", "title": "Ontology Knowledge Capture PRD"}, "prev": {"id": "ontology-knowledge-capture-open-questions", "kind": "open-questions", "path": "./13-open-questions.md", "title": "Open questions"}, "next": {"id": "ontology-knowledge-capture-roadmap", "kind": "roadmap", "path": "./18-roadmap.md", "title": "Roadmap"}}
---

# Phased release plan

![The release line](diagrams/release-line.svg)

REL-001 targets January 15, 2027. The [ordered implementation plan](appendix/rel-001-plan.md) assigns four independent work tickets and defines the offline exit checks. Each later phase requires separate review. NVIDIA discovery proposals are REL-003 candidate inputs only.

<!-- prd-forge:details -->

## Details

Every item in this document, with each of its fields.

**Roadmap link:** ./18-roadmap.md

### REL-001

**Name:** Foundation and one complete enrollment loop

**Outcomes:** Ingest DEKC and PKC fixtures with pinned claims, draft and approve the enrollment ontology at an exact digest, resolve scoped rules, generate Mermaid, and export Turtle with SKOS, OWL declarations and SHACL, each with a receipt, on the agreed host matrix.

**Requirements:** FR-001, FR-002, FR-003, FR-004, FR-005, FR-006, FR-008, FR-010, FR-012, FR-013

**Exit criteria:**

1. All offline enrollment cases pass, including clarify, expired-rule and no-match; two same-count rosters fail equality; fresh-host receipts produced on all three hosts.
2. Turtle reparses in two independent parsers with matching canonical N-Quads; SHACL validates the fixtures; Protégé opens the OWL file; every export has a receipt and no scoped rule appears as an OWL axiom.

**Objectives:** O-001, O-002

**Journey stages:** ST-001, ST-002, ST-003, ST-004

### REL-002

**Name:** More evidence and analytics interchange

**Outcomes:** Add PRD Forge and SAC evidence, export a pinned Apache Ossie Layer 1 profile, add a second SHACL engine and an OWL quality report, and carry full provenance in RDF.

**Requirements:** FR-007

**Exit criteria:**

1. Four source families pass the REL-001 fixtures; the Ossie export validates against its pinned spec commit and survives a dbt round trip; unsupported constructs are reported.

**Objectives:** O-001, O-002

### REL-003

**Name:** Discovery and governed operations

**Outcomes:** Import RDF, OWL, SKOS and Ossie, including external discovery proposals, as candidates only; add change impact and lifecycle workflows; exercise a second synthetic domain.

**Requirements:** FR-009, FR-011

**Exit criteria:**

1. Repeated import is idempotent; conflict and unauthorized inputs do not affect approved queries; second domain passes

**Objectives:** O-001, O-002

### REL-004

**Name:** Enterprise integrations

**Outcomes:** Evaluate optional catalog links and richer host delivery; keep source platform access enforcement

**Exit criteria:**

1. Governed connector and sharing scope approved separately; no requirement to replace the data catalog

**Objectives:** O-001, O-002

### On the roadmap

- REL-001:
  - RM-001 Foundation and one complete enrollment loop (now, not-started)
- REL-002:
  - RM-002 More evidence and analytics interchange (next, not-started)
- REL-003:
  - RM-003 Discovery and governed operations (later, not-started)
- REL-004:
  - RM-004 Enterprise integrations (later, not-started)

<!-- /prd-forge:details -->
