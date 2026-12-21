---
id: "ontology-knowledge-capture-scope"
kind: "scope"
schema: "prd-forge/scope@1"
title: "Pilot scope"
status: "draft"
updated: "2026-12-18"
domain: "Enterprise data semantics"
section: 6
order: 70
release: "REL-001 Foundation and one complete enrollment loop"
release_line: "Capture evidence, review and approve, resolve and test, then export the approved semantic subset."
in_scope: [{"id": "IN-001", "summary": "Capture cited evidence from the two pilot source families (C-005)", "journey_stage": "ST-001", "requirements": ["FR-001", "FR-002"]}, {"id": "IN-002", "summary": "Review, approve, reject or return one synthetic enrollment ontology, with diagrams and aliases", "journey_stage": "ST-002", "requirements": ["FR-003", "FR-004", "FR-013"]}, {"id": "IN-003", "summary": "Resolve scoped rules by purpose and date, and compare rosters beyond the total", "journey_stage": "ST-003", "requirements": ["FR-005", "FR-006", "FR-010"]}, {"id": "IN-004", "summary": "Share the approved ontology in standard formats, each with a record of what was lost", "journey_stage": "ST-004", "requirements": ["FR-008", "FR-012"]}]
out_of_scope: [{"id": "OUT-001", "summary": "Importing outside ontologies and machine-proposed definitions", "revisit": "REL-003, after REL-001 shows that approval and loss records hold for exports"}, {"id": "OUT-002", "summary": "Evidence from requirement and architecture sources", "revisit": "REL-002, after the two pilot source families pass every REL-001 fixture"}, {"id": "OUT-003", "summary": "Handing metrics to analytics tools", "revisit": "REL-002, once the analytics format publishes a release to pin (Q-008)"}, {"id": "OUT-004", "summary": "Automatic inference of new facts and newer draft standards", "revisit": "REL-004, when a named consumer needs classification and the standards reach W3C Recommendation"}, {"id": "OUT-005", "summary": "Previewing the effect of a rule change", "revisit": "REL-003, after a second synthetic domain exists to show cross-artifact impact"}]
non_goals: ["We are not replacing data catalogs, storage, databases, or platform access controls, because ONKC owns meaning, not data or permissions.", "We are not running model-generated warehouse queries, crawling unapproved sources, or publishing automatically, because every approved meaning must trace to a person and a source.", "We are not building a general-purpose reasoner or promising lossless conversion, because scoped business rules do not survive in those forms and we report loss instead."]
links: {"parent": {"id": "ontology-knowledge-capture", "kind": "prd", "path": "./prd.md", "title": "Ontology Knowledge Capture PRD"}, "prev": {"id": "ontology-knowledge-capture-scenarios", "kind": "scenarios", "path": "./06-scenarios.md", "title": "Scenarios and lifecycle"}, "next": {"id": "ontology-knowledge-capture-functional-requirements", "kind": "functional-requirements", "path": "./08-functional-requirements.md", "title": "Functional requirements"}}
---

# Pilot scope

The first release proves one domain and limited interoperability. No customer data, production connections, or publication are needed.

<!-- prd-forge:details -->

## Details

Every item in this document, with each of its fields.

**Release:** REL-001 Foundation and one complete enrollment loop

**Release line:** Capture evidence, review and approve, resolve and test, then export the approved semantic subset.

**Non-goals:**

- We are not replacing data catalogs, storage, databases, or platform access controls, because ONKC owns meaning, not data or permissions.
- We are not running model-generated warehouse queries, crawling unapproved sources, or publishing automatically, because every approved meaning must trace to a person and a source.
- We are not building a general-purpose reasoner or promising lossless conversion, because scoped business rules do not survive in those forms and we report loss instead.

### In scope in detail

#### IN-001

**Summary:** Capture cited evidence from the two pilot source families (C-005)

**Journey stage:** ST-001

**Requirements:** FR-001, FR-002

#### IN-002

**Summary:** Review, approve, reject or return one synthetic enrollment ontology, with diagrams and aliases

**Journey stage:** ST-002

**Requirements:** FR-003, FR-004, FR-013

#### IN-003

**Summary:** Resolve scoped rules by purpose and date, and compare rosters beyond the total

**Journey stage:** ST-003

**Requirements:** FR-005, FR-006, FR-010

#### IN-004

**Summary:** Share the approved ontology in standard formats, each with a record of what was lost

**Journey stage:** ST-004

**Requirements:** FR-008, FR-012

### Out of scope in detail

#### OUT-001

**Summary:** Importing outside ontologies and machine-proposed definitions

**Revisit:** REL-003, after REL-001 shows that approval and loss records hold for exports

#### OUT-002

**Summary:** Evidence from requirement and architecture sources

**Revisit:** REL-002, after the two pilot source families pass every REL-001 fixture

#### OUT-003

**Summary:** Handing metrics to analytics tools

**Revisit:** REL-002, once the analytics format publishes a release to pin (Q-008)

#### OUT-004

**Summary:** Automatic inference of new facts and newer draft standards

**Revisit:** REL-004, when a named consumer needs classification and the standards reach W3C Recommendation

#### OUT-005

**Summary:** Previewing the effect of a rule change

**Revisit:** REL-003, after a second synthetic domain exists to show cross-artifact impact

<!-- /prd-forge:details -->
