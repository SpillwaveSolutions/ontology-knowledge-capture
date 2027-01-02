---
id: "ontology-knowledge-capture-open-questions"
kind: "open-questions"
schema: "prd-forge/open-questions@1"
title: "Open questions"
status: "draft"
updated: "2027-01-01"
domain: "Enterprise data semantics"
section: 12
order: 130
questions: [{"id": "Q-001", "question": "Which repository and namespace should own the plugin and sample bundles?", "decider": "Rick Hightower", "by": "2026-12-22", "answer": "A new repository, SpillwaveSolutions/ontology-knowledge-capture, as its own ContentPack like DEKC and PKC.", "answered": "2026-12-18"}, {"id": "Q-002", "question": "Which maintained format versions and supported subsets will be pinned for each adapter?", "decider": "Plugin maintainer", "by": "2026-12-29"}, {"id": "Q-003", "question": "Who owns the first non-synthetic pilot, if approved, and what sources can be used?", "decider": "Rick Hightower", "by": "2027-01-08"}, {"id": "Q-004", "question": "What is the baseline resolution success and review time on representative tasks without ONKC?", "decider": "Pilot lead", "by": "2027-01-08"}, {"id": "Q-005", "question": "Who owns the base namespace for ONKC identifiers, and may it ever resolve publicly?", "decider": "Rick Hightower", "by": "2026-12-22", "answer": "Spillwave owns one https base namespace. It does not resolve publicly during the pilot. Public resolution is decided later.", "answered": "2026-12-18"}, {"id": "Q-006", "question": "Confirm the narrow REL-001: DEKC and PKC only, with the Ossie export in REL-002 (council and Antigravity recommendation)?", "decider": "Rick Hightower", "by": "2026-12-22", "answer": "Yes. REL-001 uses DEKC and PKC evidence only; the Apache Ossie export moves to REL-002.", "answered": "2026-12-18"}, {"id": "Q-007", "question": "May candidate claims be drafted with model assistance, or only by deterministic extraction from sources, in REL-001?", "decider": "Rick Hightower", "by": "2026-12-22", "answer": "Yes. AI may draft claims. Drafted claims are candidates and never approved by the drafting step.", "answered": "2026-12-18"}, {"id": "Q-008", "question": "Which Apache Ossie spec commit will REL-002 pin?", "decider": "Plugin maintainer", "by": "2027-01-15"}, {"id": "Q-009", "question": "What is the REL-001 target date, so the December 29 fixture dependencies can be checked against it?", "decider": "Rick Hightower", "by": "2026-12-22", "answer": "REL-001 targets January 15, 2027.", "answered": "2026-12-18"}, {"id": "Q-010", "question": "How does ONKC know that an authorized steward approved a revision?", "decider": "Rick Hightower", "by": "2026-12-22", "answer": "A record in Git says that the steward accepted the revision. It names the steward, the date and the exact digest. ONKC checks the digest and does not check who wrote the record, as in PKC, SAC and DEKC. This is the third answer. The first, on 2026-12-18, was approval of the pull request on GitHub. The second, on 2026-12-27, was a signature with Touch ID. An agent proposed and recommended it, and Rick picked it on a decision card. On 2027-01-01 Rick called it more than ONKC needs, made the record the default and kept Touch ID as an option that a project can require. Version 0.2.0 asks every project for the signature. Later versions ask only the projects that require it.", "answered": "2026-12-18"}, {"id": "Q-011", "question": "What literal HTTPS base, including the trailing delimiter, should the non-resolving Spillwave pilot use?", "decider": "Rick Hightower", "by": "2026-12-22", "answer": "https://ns.spillwave.com/onkc/ (a separate ns host on spillwave.com; non-resolving during the pilot).", "answered": "2026-12-21"}]
links: {"parent": {"id": "ontology-knowledge-capture", "kind": "prd", "path": "./prd.md", "title": "Ontology Knowledge Capture PRD"}, "prev": {"id": "ontology-knowledge-capture-assumptions-risks-dependencies", "kind": "assumptions-risks-dependencies", "path": "./12-assumptions-risks-dependencies.md", "title": "Assumptions, risks and dependencies"}, "next": {"id": "ontology-knowledge-capture-release-plan", "kind": "release-plan", "path": "./14-release-plan.md", "title": "Phased release plan"}}
---

# Open questions

Dates are proposed decision checkpoints, not implementation or publication commitments. The synthetic pilot and its specification do not depend on a real customer dataset.

<!-- prd-forge:details -->

## Details

Every item in this document, with each of its fields.

### Q-001

**Question:** Which repository and namespace should own the plugin and sample bundles?

**Decider:** Rick Hightower

**By:** 2026-12-22

**Answer:** A new repository, SpillwaveSolutions/ontology-knowledge-capture, as its own ContentPack like DEKC and PKC.

**Answered:** 2026-12-18

### Q-002

**Question:** Which maintained format versions and supported subsets will be pinned for each adapter?

**Decider:** Plugin maintainer

**By:** 2026-12-29

### Q-003

**Question:** Who owns the first non-synthetic pilot, if approved, and what sources can be used?

**Decider:** Rick Hightower

**By:** 2027-01-08

### Q-004

**Question:** What is the baseline resolution success and review time on representative tasks without ONKC?

**Decider:** Pilot lead

**By:** 2027-01-08

### Q-005

**Question:** Who owns the base namespace for ONKC identifiers, and may it ever resolve publicly?

**Decider:** Rick Hightower

**By:** 2026-12-22

**Answer:** Spillwave owns one https base namespace. It does not resolve publicly during the pilot. Public resolution is decided later.

**Answered:** 2026-12-18

### Q-006

**Question:** Confirm the narrow REL-001: DEKC and PKC only, with the Ossie export in REL-002 (council and Antigravity recommendation)?

**Decider:** Rick Hightower

**By:** 2026-12-22

**Answer:** Yes. REL-001 uses DEKC and PKC evidence only; the Apache Ossie export moves to REL-002.

**Answered:** 2026-12-18

### Q-007

**Question:** May candidate claims be drafted with model assistance, or only by deterministic extraction from sources, in REL-001?

**Decider:** Rick Hightower

**By:** 2026-12-22

**Answer:** Yes. AI may draft claims. Drafted claims are candidates and never approved by the drafting step.

**Answered:** 2026-12-18

### Q-008

**Question:** Which Apache Ossie spec commit will REL-002 pin?

**Decider:** Plugin maintainer

**By:** 2027-01-15

### Q-009

**Question:** What is the REL-001 target date, so the December 29 fixture dependencies can be checked against it?

**Decider:** Rick Hightower

**By:** 2026-12-22

**Answer:** REL-001 targets January 15, 2027.

**Answered:** 2026-12-18

### Q-010

**Question:** How does ONKC know that an authorized steward approved a revision?

**Decider:** Rick Hightower

**By:** 2026-12-22

**Answer:** A record in Git says that the steward accepted the revision. It names the steward, the date and the exact digest. ONKC checks the digest and does not check who wrote the record, as in PKC, SAC and DEKC. This is the third answer. The first, on 2026-12-18, was approval of the pull request on GitHub. The second, on 2026-12-27, was a signature with Touch ID. An agent proposed and recommended it, and Rick picked it on a decision card. On 2027-01-01 Rick called it more than ONKC needs, made the record the default and kept Touch ID as an option that a project can require. Version 0.2.0 asks every project for the signature. Later versions ask only the projects that require it.

**Answered:** 2026-12-18

### Q-011

**Question:** What literal HTTPS base, including the trailing delimiter, should the non-resolving Spillwave pilot use?

**Decider:** Rick Hightower

**By:** 2026-12-22

<!-- /prd-forge:details -->
