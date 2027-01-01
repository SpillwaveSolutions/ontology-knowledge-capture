---
id: "ontology-knowledge-capture-constraints"
kind: "constraints"
schema: "prd-forge/constraints@1"
title: "Constraints"
status: "draft"
updated: "2027-01-01"
domain: "Enterprise data semantics"
section: 9
order: 100
constraints: [{"id": "C-001", "category": "policy", "statement": "Source access and approval are separate from ontology authoring.", "authority": "Product direction", "verification": "Denied evidence and unauthorized approval fixtures must pass."}, {"id": "C-002", "category": "firm", "statement": "Deliver as a universal plugin with one common semantic contract. Initial hosts: Claude Code, Codex and Grok Build.", "authority": "Rick Hightower product direction", "verification": "Verify clean installations and comparable outcomes."}, {"id": "C-003", "category": "standard", "statement": "Pilot exports conform to W3C RDF 1.1 Turtle with SKOS labels, OWL 2 declarations only (classes, properties, hierarchy, labels, version, deprecation), and SHACL 1.0 shapes. REL-002 adds Apache Ossie Layer 1 at a pinned spec commit. Inverse, cardinality and scoped rules export only as SHACL or are reported as lost.", "authority": "Rick Hightower product direction, from the ticket 510 research and Tech Council review", "applies_to": ["FR-007", "FR-008", "FR-012"], "verification": "Two independent parsers produce matching canonical N-Quads; SHACL validates the fixtures; a standard OWL editor opens the OWL file; the Ossie export validates against its pinned schema.", "nfr": ["NFR-006"]}, {"id": "C-004", "category": "firm", "statement": "Review diagrams are generated as Mermaid inside the ontology Markdown, from the same revision as the text.", "authority": "Rick Hightower product direction (ticket 510)", "applies_to": ["FR-004"], "verification": "Diagrams render without errors and use the ontology identifiers."}, {"id": "C-005", "category": "firm", "statement": "REL-001 evidence comes from the DEKC and PKC packs only; PRD Forge and SAC evidence join in REL-002.", "authority": "Rick Hightower, decision Q-006 on 2026-12-18", "applies_to": ["FR-001"], "verification": "The pilot fixture set holds DEKC and PKC bundles only."}, {"id": "C-006", "category": "policy", "statement": "An ontology revision is approved when a record in Git says that the steward accepted it and names its exact digest. ONKC checks the digest, not who wrote the record. A project can require a steward's Touch ID signature as well, and then the record alone approves nothing. AI may draft claims, but a drafted claim stays a candidate until that approval. An agent may write the record only after the steward accepts that exact revision.", "authority": "Rick Hightower, decision Q-007 on 2026-12-18 and his decisions on 2027-01-01 to simplify approval and keep Touch ID as an option (Q-010)", "applies_to": ["FR-002", "FR-003"], "verification": "A revision without an accepted record for its digest resolves as not approved; so does one without a valid signature in a project that requires it; an AI-drafted claim appears as a candidate."}]
links: {"parent": {"id": "ontology-knowledge-capture", "kind": "prd", "path": "./prd.md", "title": "Ontology Knowledge Capture PRD"}, "prev": {"id": "ontology-knowledge-capture-nonfunctional-requirements", "kind": "nonfunctional-requirements", "path": "./09-nonfunctional-requirements.md", "title": "Nonfunctional requirements"}, "next": {"id": "ontology-knowledge-capture-decision-rights", "kind": "decision-rights", "path": "./11-decision-rights.md", "title": "Decision rights"}}
---

# Constraints

Keep review actions and artifacts scoped to authorized projects. The [pilot profile and synthetic trust boundary](appendix/rel-001-contract.md) govern local evidence capture, human review and export. The fixture replay cannot approve a real artifact.

<!-- prd-forge:details -->

## Details

Every item in this document, with each of its fields.

### C-001

**Statement:** Source access and approval are separate from ontology authoring.

**Category:** policy

**Authority:** Product direction

**Verification:** Denied evidence and unauthorized approval fixtures must pass.

### C-002

**Statement:** Deliver as a universal plugin with one common semantic contract. Initial hosts: Claude Code, Codex and Grok Build.

**Category:** firm

**Authority:** Rick Hightower product direction

**Verification:** Verify clean installations and comparable outcomes.

### C-003

**Statement:** Pilot exports conform to W3C RDF 1.1 Turtle with SKOS labels, OWL 2 declarations only (classes, properties, hierarchy, labels, version, deprecation), and SHACL 1.0 shapes. REL-002 adds Apache Ossie Layer 1 at a pinned spec commit. Inverse, cardinality and scoped rules export only as SHACL or are reported as lost.

**Category:** standard

**Authority:** Rick Hightower product direction, from the ticket 510 research and Tech Council review

**Verification:** Two independent parsers produce matching canonical N-Quads; SHACL validates the fixtures; a standard OWL editor opens the OWL file; the Ossie export validates against its pinned schema.

**Applies to:** FR-007, FR-008, FR-012

**Nfr:** NFR-006

### C-004

**Statement:** Review diagrams are generated as Mermaid inside the ontology Markdown, from the same revision as the text.

**Category:** firm

**Authority:** Rick Hightower product direction (ticket 510)

**Verification:** Diagrams render without errors and use the ontology identifiers.

**Applies to:** FR-004

### C-005

**Statement:** REL-001 evidence comes from the DEKC and PKC packs only; PRD Forge and SAC evidence join in REL-002.

**Category:** firm

**Authority:** Rick Hightower, decision Q-006 on 2026-12-18

**Verification:** The pilot fixture set holds DEKC and PKC bundles only.

**Applies to:** FR-001

### C-006

**Statement:** An ontology revision is approved when a record in Git says that the steward accepted it and names its exact digest. ONKC checks the digest, not who wrote the record. A project can require a steward's Touch ID signature as well, and then the record alone approves nothing. AI may draft claims, but a drafted claim stays a candidate until that approval. An agent may write the record only after the steward accepts that exact revision.

**Category:** policy

**Authority:** Rick Hightower, decision Q-007 on 2026-12-18 and his decisions on 2027-01-01 to simplify approval and keep Touch ID as an option (Q-010)

**Verification:** A revision without an accepted record for its digest resolves as not approved; so does one without a valid signature in a project that requires it; an AI-drafted claim appears as a candidate.

**Applies to:** FR-002, FR-003

<!-- /prd-forge:details -->
