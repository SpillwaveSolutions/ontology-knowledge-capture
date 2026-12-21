---
type: DecisionRecord
title: Include students on leave in advising outreach
description: Advising outreach contacts distinct registered or on-leave students as of the supplied date. Held-back revision with an earlier end date.
status: accepted
tags: [decision, enrollment, advising, onkc-fixture, synthetic, holdout]
wiki_key: adr-advising-outreach-enrollment
truth_state: current
links:
- target: /glossary/enrolled.md
  rel: decides
---

# Include students on leave in advising outreach

Synthetic test data for ONKC REL-001. Held-back revision.

## Decision {#outreach-rule}

For advising outreach, a student is enrolled when the student holds a registration with status `registered` or `on-leave` as of the date the advisor supplies. Count each student once, by stable student ID. The rule applies from 2026-09-01 through 2026-12-15. Students on leave are included on purpose, because advisors contact them before they return.
