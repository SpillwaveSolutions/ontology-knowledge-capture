---
id: "ontology-knowledge-capture-scenarios"
kind: "scenarios"
schema: "prd-forge/scenarios@1"
title: "Scenarios and lifecycle"
status: "draft"
updated: "2026-12-20"
domain: "Enterprise data semantics"
section: 5
order: 60
scenarios: [{"id": "SC-001", "journey": "J-001", "persona": "PER-003", "variant": "happy", "context": "Authorized DEKC and PKC evidence for a synthetic enrollment ontology", "trigger": "Prepare an annual census with a steward and a data engineer", "course": ["Capture pinned assertions and resolve the advising conflict", "Inspect the generated review document and approve the exact revision", "Resolve annual census on the fixture date and compare student IDs", "Export and inspect each format receipt"], "expected_outcome": "The approved census rule resolves to a source-cited, de-duplicated roster and independently validated local exports", "priority": "must", "stages": ["ST-001", "ST-002", "ST-003", "ST-004"]}, {"id": "SC-002", "journey": "J-001", "persona": "PER-003", "variant": "alternate", "context": "Two different business purposes match enrolled", "trigger": "Ask who is currently enrolled", "course": ["Find both eligible meanings", "Ask which report the user is preparing"], "expected_outcome": "No guessed definition or SQL", "priority": "must"}, {"id": "SC-003", "journey": "J-001", "persona": "PER-003", "variant": "exception", "context": "Two rosters have equal counts and different members", "trigger": "Validate rosters", "course": ["Compare both differences", "Flag missing and unexpected IDs"], "expected_outcome": "Reject equivalence despite matching counts", "priority": "must"}, {"id": "SC-004", "journey": "J-001", "persona": "PER-002", "variant": "exception", "context": "New evidence conflicts with an approved assertion", "trigger": "Import the changed source", "course": ["Keep the approved revision", "Expose the conflict to a steward"], "expected_outcome": "New interpretation remains candidate; a correction requires explicit approval", "priority": "must"}]
links: {"parent": {"id": "ontology-knowledge-capture", "kind": "prd", "path": "./prd.md", "title": "Ontology Knowledge Capture PRD"}, "prev": {"id": "ontology-knowledge-capture-journeys", "kind": "journeys", "path": "./05-user-journeys.md", "title": "Golden journey"}, "next": {"id": "ontology-knowledge-capture-scope", "kind": "scope", "path": "./07-scope.md", "title": "Pilot scope"}}
---

# Scenarios and lifecycle

![SC-001 scenario](diagrams/SC-001.svg)

![SC-002 scenario](diagrams/SC-002.svg)

![SC-003 scenario](diagrams/SC-003.svg)

![SC-004 scenario](diagrams/SC-004.svg)

Additional negative fixtures cover broken pointers, denied evidence, expired definitions, contradictory status rules, incomplete evidence bundles, and silent export loss. A reviewer may reject or supersede a proposal without overwriting history.

<!-- prd-forge:details -->

## Details

Every item in this document, with each of its fields.

### SC-001

**Context:** Authorized DEKC and PKC evidence for a synthetic enrollment ontology

**Journey:** J-001

**Persona:** PER-003

**Variant:** happy

**Trigger:** Prepare an annual census with a steward and a data engineer

**Course:**

1. Capture pinned assertions and resolve the advising conflict
2. Inspect the generated review document and approve the exact revision
3. Resolve annual census on the fixture date and compare student IDs
4. Export and inspect each format receipt

**Expected outcome:** The approved census rule resolves to a source-cited, de-duplicated roster and independently validated local exports

**Priority:** must

**Stages:** ST-001, ST-002, ST-003, ST-004

### SC-002

**Context:** Two different business purposes match enrolled

**Journey:** J-001

**Persona:** PER-003

**Variant:** alternate

**Trigger:** Ask who is currently enrolled

**Course:**

1. Find both eligible meanings
2. Ask which report the user is preparing

**Expected outcome:** No guessed definition or SQL

**Priority:** must

### SC-003

**Context:** Two rosters have equal counts and different members

**Journey:** J-001

**Persona:** PER-003

**Variant:** exception

**Trigger:** Validate rosters

**Course:**

1. Compare both differences
2. Flag missing and unexpected IDs

**Expected outcome:** Reject equivalence despite matching counts

**Priority:** must

### SC-004

**Context:** New evidence conflicts with an approved assertion

**Journey:** J-001

**Persona:** PER-002

**Variant:** exception

**Trigger:** Import the changed source

**Course:**

1. Keep the approved revision
2. Expose the conflict to a steward

**Expected outcome:** New interpretation remains candidate; a correction requires explicit approval

**Priority:** must

<!-- /prd-forge:details -->
