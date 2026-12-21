---
type: DecisionRecord
title: Count annual census enrollment at the census date
description: Annual census counts distinct registered students on the census date.
status: accepted
tags: [decision, enrollment, onkc-fixture, synthetic]
wiki_key: adr-annual-census-enrollment
truth_state: current
links:
- target: /glossary/enrolled.md
  rel: decides
---

# Count annual census enrollment at the census date

Synthetic test data for ONKC REL-001. Revision B of this record, used to show that an edit drops approval.

## Decision {#census-rule}

For the annual census report, a student is enrolled when the student holds at least one registration with status `registered` on the census date, 2026-10-01. Count each student once, by stable student ID, no matter how many registrations they hold. The rule applies on 2026-10-01 only. Registrations entered after the census date do not count.
