---
id: "ontology-knowledge-capture-journeys"
kind: "journeys"
schema: "prd-forge/journeys@1"
title: "Golden journey"
status: "draft"
updated: "2026-12-18"
domain: "Enterprise data semantics"
section: 5
order: 50
journeys: [{"id": "J-001", "persona": "PER-001", "goal": "Turn scattered evidence into an approved, useful and portable ontology", "trigger": "Conflicting answers to a question with real business consequences", "golden_thread": true, "stages": [{"id": "ST-001", "name": "Collect evidence", "actor": "Data engineer", "steps": ["Select and preview authorized evidence", "Review citations and unresolved conflicts"], "acceptance": ["Given two authorized source snapshots (DEKC and PKC), when a bundle is captured twice, then candidate identities and source revisions remain stable."], "decision": "Include only evidence in scope", "inputs": ["Scoped source references"], "outputs": ["Evidence-backed candidates"]}, {"id": "ST-002", "name": "Propose and review meaning", "actor": "Data steward", "steps": ["Inspect concepts, rule scopes and diagrams", "Verify against the original evidence", "Approve or return the exact proposed revision"], "acceptance": ["Given a candidate with conflicting evidence, when the steward has not approved an exact revision, then the candidate stays unavailable to approved-only consumers."], "decision": "Approve, reject or return for revision", "inputs": ["Candidate and its citations"], "outputs": ["Approved exact revision and diagrams"]}, {"id": "ST-003", "name": "Resolve and verify", "actor": "Agent-enabled analyst", "steps": ["Ask a question in report context", "Inspect the applied version and acceptance evidence"], "acceptance": ["Given two eligible rules for enrolled, when the purpose is missing, then the result asks which report rather than selecting a rule."], "decision": "Use the cited rule or clarify", "inputs": ["Question, purpose and effective date"], "outputs": ["Cited answer, clarification or no match"], "moment_of_truth": true}, {"id": "ST-004", "name": "Share approved meaning", "actor": "Data engineer", "steps": ["Select a target format and an approved revision", "Review any loss report before handoff"], "acceptance": ["Given an approved definition with an unsupported construct, when an export is requested, then the unsupported element is named and never silently omitted."], "decision": "Accept explicit limitations or stop", "inputs": ["Approved revision and target profile"], "outputs": ["Export and fidelity report"]}], "pain_points": ["Meaning depends on purpose, time and grain"], "needs": ["Citations, an owner, verified queries and human review"], "end_state": "A cited rule answers or clarifies the question; a vetted export is available", "objectives": ["O-001", "O-002"]}]
links: {"parent": {"id": "ontology-knowledge-capture", "kind": "prd", "path": "./prd.md", "title": "Ontology Knowledge Capture PRD"}, "prev": {"id": "ontology-knowledge-capture-personas", "kind": "personas", "path": "./04-personas.md", "title": "Personas"}, "next": {"id": "ontology-knowledge-capture-scenarios", "kind": "scenarios", "path": "./06-scenarios.md", "title": "Scenarios and lifecycle"}}
---

# Golden journey

Synthetic university fixture: census counts each student registered on the census date once; advising calls students on leave today. Two 32,000-person roster fixtures differ by one person in each direction.

## J-001 · From evidence to local export

![J-001 journey diagram](diagrams/J-001.svg)

<!-- prd-forge:details -->

## Details

Every item in this document, with each of its fields.

### J-001

**Goal:** Turn scattered evidence into an approved, useful and portable ontology

**Persona:** PER-001

**Trigger:** Conflicting answers to a question with real business consequences

**Golden thread:** yes

**Pain points:** Meaning depends on purpose, time and grain

**Needs:** Citations, an owner, verified queries and human review

**End state:** A cited rule answers or clarifies the question; a vetted export is available

**Objectives:** O-001, O-002

**Stages**

#### ST-001

**Name:** Collect evidence

**Actor:** Data engineer

**Steps:**

1. Select and preview authorized evidence
2. Review citations and unresolved conflicts

**Acceptance:**

1. Given two authorized source snapshots (DEKC and PKC), when a bundle is captured twice, then candidate identities and source revisions remain stable.

**Decision:** Include only evidence in scope

**Inputs:** Scoped source references

**Outputs:** Evidence-backed candidates

#### ST-002

**Name:** Propose and review meaning

**Actor:** Data steward

**Steps:**

1. Inspect concepts, rule scopes and diagrams
2. Verify against the original evidence
3. Approve or return the exact proposed revision

**Acceptance:**

1. Given a candidate with conflicting evidence, when the steward has not approved an exact revision, then the candidate stays unavailable to approved-only consumers.

**Decision:** Approve, reject or return for revision

**Inputs:** Candidate and its citations

**Outputs:** Approved exact revision and diagrams

#### ST-003

**Name:** Resolve and verify

**Actor:** Agent-enabled analyst

**Steps:**

1. Ask a question in report context
2. Inspect the applied version and acceptance evidence

**Acceptance:**

1. Given two eligible rules for enrolled, when the purpose is missing, then the result asks which report rather than selecting a rule.

**Decision:** Use the cited rule or clarify

**Inputs:** Question, purpose and effective date

**Outputs:** Cited answer, clarification or no match

**Moment of truth:** yes

#### ST-004

**Name:** Share approved meaning

**Actor:** Data engineer

**Steps:**

1. Select a target format and an approved revision
2. Review any loss report before handoff

**Acceptance:**

1. Given an approved definition with an unsupported construct, when an export is requested, then the unsupported element is named and never silently omitted.

**Decision:** Accept explicit limitations or stop

**Inputs:** Approved revision and target profile

**Outputs:** Export and fidelity report

<!-- /prd-forge:details -->
