---
id: "ontology-knowledge-capture-assumptions-risks-dependencies"
kind: "assumptions-risks-dependencies"
schema: "prd-forge/assumptions-risks-dependencies@1"
title: "Assumptions, risks and dependencies"
status: "draft"
updated: "2026-12-20"
domain: "Enterprise data semantics"
section: 11
order: 120
assumptions: [{"id": "A-001", "assumption": "The source projects can provide versioned Markdown, graph records or documented exports", "if_false": "Use a bounded manual import with pinned references"}]
risks: [{"id": "R-001", "risk": "Existing query practice is mistaken for policy", "likelihood": "high", "impact": "high", "mitigation": "Require source separation and explicit steward approval.", "owner": "Data steward"}, {"id": "R-002", "risk": "Interchange subtly changes semantics", "likelihood": "high", "impact": "high", "mitigation": "Declare supported subsets and compare exported graphs with independently authored expectations and record loss.", "owner": "Plugin maintainer"}, {"id": "R-003", "risk": "A portable artifact exposes restricted context", "likelihood": "medium", "impact": "high", "mitigation": "Do not resolve remote pointers or export protected text by default.", "owner": "Plugin maintainer"}]
dependencies: [{"id": "D-001", "need": "Pinned DEKC and PKC sample bundles, plus a held-back fixture with a second relationship or an alternate effective date", "from": "Companion project maintainers", "status": "requested", "by": "2026-12-29"}, {"id": "D-002", "need": "Canonical interoperability fixtures and versions", "from": "Plugin maintainer", "status": "requested", "by": "2026-12-29"}]
links: {"parent": {"id": "ontology-knowledge-capture", "kind": "prd", "path": "./prd.md", "title": "Ontology Knowledge Capture PRD"}, "prev": {"id": "ontology-knowledge-capture-decision-rights", "kind": "decision-rights", "path": "./11-decision-rights.md", "title": "Decision rights"}, "next": {"id": "ontology-knowledge-capture-open-questions", "kind": "open-questions", "path": "./13-open-questions.md", "title": "Open questions"}}
---

# Assumptions, risks and dependencies

The [versioned fixture contract](appendix/rel-001-contract.md) fixes the test cases. D-001 and D-002 remain open until the fixture bytes, namespace, tool versions and expected outputs are locked by December 29, 2026.

If a source extract has no stable revision or evidence location, preserve it as unverified context, not as a basis for approval.

<!-- prd-forge:details -->

## Details

Every item in this document, with each of its fields.

### Assumptions in detail

#### A-001

**Assumption:** The source projects can provide versioned Markdown, graph records or documented exports

**If false:** Use a bounded manual import with pinned references

### Risks in detail

#### R-001

**Risk:** Existing query practice is mistaken for policy

**Likelihood:** high

**Impact:** high

**Mitigation:** Require source separation and explicit steward approval.

**Owner:** Data steward

#### R-002

**Risk:** Interchange subtly changes semantics

**Likelihood:** high

**Impact:** high

**Mitigation:** Declare supported subsets and compare exported graphs with independently authored expectations and record loss.

**Owner:** Plugin maintainer

#### R-003

**Risk:** A portable artifact exposes restricted context

**Likelihood:** medium

**Impact:** high

**Mitigation:** Do not resolve remote pointers or export protected text by default.

**Owner:** Plugin maintainer

### Dependencies in detail

#### D-001

**Need:** Pinned DEKC and PKC sample bundles, plus a held-back fixture with a second relationship or an alternate effective date

**From:** Companion project maintainers

**Status:** requested

**By:** 2026-12-29

#### D-002

**Need:** Canonical interoperability fixtures and versions

**From:** Plugin maintainer

**Status:** requested

**By:** 2026-12-29

<!-- /prd-forge:details -->
