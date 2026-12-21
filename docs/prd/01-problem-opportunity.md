---
id: "ontology-knowledge-capture-problem-opportunity"
kind: "problem-opportunity"
schema: "prd-forge/problem-opportunity@1"
title: "Problem and opportunity"
status: "draft"
updated: "2026-12-18"
domain: "Enterprise data semantics"
section: 1
order: 10
problems: [{"id": "P-001", "statement": "An agent can write valid SQL and still answer the wrong business question.", "who": "Analyst and data engineer", "evidence": ["Synthetic university fixture: census counts each student registered on the census date once; advising calls students on leave today. Two 32,000-person roster fixtures differ by one person in each direction."], "why_now": "Agent outputs are useful only when the organization can establish which meaning governs a decision.", "cost_of_inaction": "A plausible total can hide a wrong roster, forcing manual reconciliation."}, {"id": "P-002", "statement": "Legacy rules are spread across requirements, decisions, architecture and data assets.", "who": "Domain steward", "evidence": ["Owner discussion and synthetic walkthrough; real-world baseline has not been measured."], "why_now": "Existing code and dashboard logic show what ran, not necessarily what policy intended.", "cost_of_inaction": "Teams repeat discovery and can revive obsolete definitions when maintainers leave."}]
links: {"parent": {"id": "ontology-knowledge-capture", "kind": "prd", "path": "./prd.md", "title": "Ontology Knowledge Capture PRD"}, "prev": {"id": "ontology-knowledge-capture", "kind": "prd", "path": "./prd.md", "title": "Ontology Knowledge Capture PRD"}, "next": {"id": "ontology-knowledge-capture-customer-market", "kind": "customer-market", "path": "./02-customer-market.md", "title": "Customer and alternatives"}}
---

# Problem and opportunity

A catalog can find a table. ONKC should help people and agents know what a term means, when it applies, and who agreed to it. It is not a replacement for storage, query execution or platform permissions.

<!-- prd-forge:details -->

## Details

Every item in this document, with each of its fields.

### P-001

**Statement:** An agent can write valid SQL and still answer the wrong business question.

**Who:** Analyst and data engineer

**Evidence:** Synthetic university fixture: census counts each student registered on the census date once; advising calls students on leave today. Two 32,000-person roster fixtures differ by one person in each direction.

**Why now:** Agent outputs are useful only when the organization can establish which meaning governs a decision.

**Cost of inaction:** A plausible total can hide a wrong roster, forcing manual reconciliation.

### P-002

**Statement:** Legacy rules are spread across requirements, decisions, architecture and data assets.

**Who:** Domain steward

**Evidence:** Owner discussion and synthetic walkthrough; real-world baseline has not been measured.

**Why now:** Existing code and dashboard logic show what ran, not necessarily what policy intended.

**Cost of inaction:** Teams repeat discovery and can revive obsolete definitions when maintainers leave.

<!-- /prd-forge:details -->
