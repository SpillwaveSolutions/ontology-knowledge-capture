---
id: "ontology-knowledge-capture-decision-rights"
kind: "decision-rights"
schema: "prd-forge/decision-rights@1"
title: "Decision rights"
status: "draft"
updated: "2026-12-18"
domain: "Enterprise data semantics"
section: 10
order: 110
decisions: [{"id": "TR-001", "decision": "Approve, reject, supersede or retire a business definition", "approver": "PER-002", "delegable_to_agent": false, "never_delegated": true, "stages": ["ST-002"], "evidence_required": "Pinned sources, proposed scope, acceptance tests, and exact revision", "escalation": "Return proposal to engineer if evidence is missing", "agent_role": "proposes"}, {"id": "TR-002", "decision": "Release an outward-facing ontology or export", "approver": "PER-002", "delegable_to_agent": false, "never_delegated": true, "stages": ["ST-004"], "evidence_required": "Approved snapshot, scope and visibility check, explicit fidelity report", "escalation": "Stop if provenance or permissions are incomplete", "agent_role": "proposes"}, {"id": "TR-003", "stages": ["ST-001"], "approver": "PER-001", "decision": "Authorize evidence scope", "delegable_to_agent": false, "never_delegated": true, "agent_role": "proposes", "evidence_required": "Authorized immutable source references and declared boundary."}, {"id": "TR-004", "stages": ["ST-003"], "approver": "PER-003", "decision": "Name the intended business context", "delegable_to_agent": false, "never_delegated": true, "agent_role": "proposes", "evidence_required": "Report purpose, effective date and scope the analyst supplies."}]
links: {"parent": {"id": "ontology-knowledge-capture", "kind": "prd", "path": "./prd.md", "title": "Ontology Knowledge Capture PRD"}, "prev": {"id": "ontology-knowledge-capture-constraints", "kind": "constraints", "path": "./10-constraints.md", "title": "Constraints"}, "next": {"id": "ontology-knowledge-capture-assumptions-risks-dependencies", "kind": "assumptions-risks-dependencies", "path": "./12-assumptions-risks-dependencies.md", "title": "Assumptions, risks and dependencies"}}
---

# Decision rights

![Who decides what](diagrams/decision-rights.svg)

No agent may convert a candidate to an authoritative definition or publish releases on its own. Assign a genuine steward for each production domain.

<!-- prd-forge:details -->

## Details

Every item in this document, with each of its fields.

### TR-001

**Decision:** Approve, reject, supersede or retire a business definition

**Approver:** PER-002

**Delegable to an agent:** no

**Never delegated:** yes

**Stages:** ST-002

**Evidence required:** Pinned sources, proposed scope, acceptance tests, and exact revision

**Escalation:** Return proposal to engineer if evidence is missing

**Agent role:** proposes

### TR-002

**Decision:** Release an outward-facing ontology or export

**Approver:** PER-002

**Delegable to an agent:** no

**Never delegated:** yes

**Stages:** ST-004

**Evidence required:** Approved snapshot, scope and visibility check, explicit fidelity report

**Escalation:** Stop if provenance or permissions are incomplete

**Agent role:** proposes

### TR-003

**Decision:** Authorize evidence scope

**Approver:** PER-001

**Delegable to an agent:** no

**Never delegated:** yes

**Stages:** ST-001

**Evidence required:** Authorized immutable source references and declared boundary.

**Agent role:** proposes

### TR-004

**Decision:** Name the intended business context

**Approver:** PER-003

**Delegable to an agent:** no

**Never delegated:** yes

**Stages:** ST-003

**Evidence required:** Report purpose, effective date and scope the analyst supplies.

**Agent role:** proposes

<!-- /prd-forge:details -->
