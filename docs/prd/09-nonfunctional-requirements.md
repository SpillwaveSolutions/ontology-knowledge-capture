---
id: "ontology-knowledge-capture-nonfunctional-requirements"
kind: "nonfunctional-requirements"
schema: "prd-forge/nonfunctional-requirements@1"
title: "Nonfunctional requirements"
status: "draft"
updated: "2026-12-20"
domain: "Enterprise data semantics"
section: 8
order: 90
requirements: [{"id": "NFR-001", "category": "accuracy", "statement": "Do not treat uncertainty as certainty", "metric": "Incorrect resolutions in critical offline fixtures", "target": "0", "measurement": "Run the ambiguity, date and roster fixture matrix", "priority": "must", "applies_to": ["ST-001", "ST-002", "ST-003", "ST-004"]}, {"id": "NFR-002", "category": "security", "statement": "Respect source permissions and separate approvals from imports", "metric": "Protected snippets disclosed or unauthorized approvals accepted", "target": "0", "measurement": "Verify deny cases, path boundaries, and private citations", "priority": "must", "applies_to": ["ST-001", "ST-002", "ST-003", "ST-004"]}, {"id": "NFR-003", "category": "durability", "statement": "Retain version and provenance through recovery", "metric": "Approved revisions reproducible by version", "target": "100% of pilot fixtures", "measurement": "Restore a prior snapshot and rerun the resolution and export", "priority": "must", "applies_to": ["ST-001", "ST-002", "ST-003", "ST-004"]}, {"id": "NFR-004", "category": "observability", "statement": "Record traceable outcomes without leaking source content", "metric": "Decision receipts with version, actor, status and reason", "target": "100% of pilot events", "measurement": "Inspect approve, reject, resolve, no-match and export receipts", "priority": "must", "applies_to": ["ST-001", "ST-002", "ST-003", "ST-004"]}, {"id": "NFR-005", "category": "supportability", "statement": "Keep host-specific behavior limited to adapters", "metric": "Pilot hosts agreeing on canonical fixture outputs", "target": "All 3 pilot hosts", "measurement": "Run clean-profile checks on Codex, Claude Code and Grok Build", "priority": "must", "applies_to": ["ST-001", "ST-002", "ST-003", "ST-004"]}, {"id": "NFR-006", "category": "accuracy", "statement": "Produce the same export for the same approved revision every time", "metric": "Canonical exports that differ across repeated runs and hosts", "target": "0", "measurement": "Export each pilot fixture twice on each host and compare canonical N-Quads and receipts", "priority": "must", "applies_to": ["ST-004"]}]
links: {"parent": {"id": "ontology-knowledge-capture", "kind": "prd", "path": "./prd.md", "title": "Ontology Knowledge Capture PRD"}, "prev": {"id": "ontology-knowledge-capture-wireframes", "kind": "wireframes", "path": "./08-wireframes.md", "title": "Ontology Markdown preview"}, "next": {"id": "ontology-knowledge-capture-constraints", "kind": "constraints", "path": "./10-constraints.md", "title": "Constraints"}}
not_applicable: [{"category": "performance", "reason": "Offline pilot records runtime; no production latency target is agreed."}, {"category": "scale", "reason": "One bounded fixture, not an enterprise capacity claim."}, {"category": "availability", "reason": "Local plugin; no hosted availability commitment."}, {"category": "privacy", "reason": "Only synthetic fixtures in this release; protected evidence remains excluded."}, {"category": "accessibility", "reason": "Markdown diagrams require equivalent labels and prose; broader host accessibility follows each host."}, {"category": "retention", "reason": "Pilot keeps prior revisions; a production retention schedule is not yet agreed."}]
---

# Nonfunctional requirements

Canonical footings should be testable offline. Do not infer platform permissions from presence in an export. Store evidence pointers and hashes by default; keep protected passages and raw records out of shareable artifacts.

<!-- prd-forge:details -->

## Details

Every item in this document, with each of its fields.

### Requirements in detail

#### NFR-001

**Statement:** Do not treat uncertainty as certainty

**Category:** accuracy

**Metric:** Incorrect resolutions in critical offline fixtures

**Target:** 0

**Measurement:** Run the ambiguity, date and roster fixture matrix

**Priority:** must

**Applies to:** ST-001, ST-002, ST-003, ST-004

#### NFR-002

**Statement:** Respect source permissions and separate approvals from imports

**Category:** security

**Metric:** Protected snippets disclosed or unauthorized approvals accepted

**Target:** 0

**Measurement:** Verify deny cases, path boundaries, and private citations

**Priority:** must

**Applies to:** ST-001, ST-002, ST-003, ST-004

#### NFR-003

**Statement:** Retain version and provenance through recovery

**Category:** durability

**Metric:** Approved revisions reproducible by version

**Target:** 100% of pilot fixtures

**Measurement:** Restore a prior snapshot and rerun the resolution and export

**Priority:** must

**Applies to:** ST-001, ST-002, ST-003, ST-004

#### NFR-004

**Statement:** Record traceable outcomes without leaking source content

**Category:** observability

**Metric:** Decision receipts with version, actor, status and reason

**Target:** 100% of pilot events

**Measurement:** Inspect approve, reject, resolve, no-match and export receipts

**Priority:** must

**Applies to:** ST-001, ST-002, ST-003, ST-004

#### NFR-005

**Statement:** Keep host-specific behavior limited to adapters

**Category:** supportability

**Metric:** Pilot hosts agreeing on canonical fixture outputs

**Target:** All 3 pilot hosts

**Measurement:** Run clean-profile checks on Codex, Claude Code and Grok Build

**Priority:** must

**Applies to:** ST-001, ST-002, ST-003, ST-004

#### NFR-006

**Statement:** Produce the same export for the same approved revision every time

**Category:** accuracy

**Metric:** Canonical exports that differ across repeated runs and hosts

**Target:** 0

**Measurement:** Export each pilot fixture twice on each host and compare canonical N-Quads and receipts

**Priority:** must

**Applies to:** ST-004

### Not applicable in detail

#### performance

**Reason:** Offline pilot records runtime; no production latency target is agreed.

#### scale

**Reason:** One bounded fixture, not an enterprise capacity claim.

#### availability

**Reason:** Local plugin; no hosted availability commitment.

#### privacy

**Reason:** Only synthetic fixtures in this release; protected evidence remains excluded.

#### accessibility

**Reason:** Markdown diagrams require equivalent labels and prose; broader host accessibility follows each host.

#### retention

**Reason:** Pilot keeps prior revisions; a production retention schedule is not yet agreed.

<!-- /prd-forge:details -->
