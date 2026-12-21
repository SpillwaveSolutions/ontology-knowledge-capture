---
type: LineagePath
title: registration-to-enrollment-roster
description: Synthetic lineage from the registration table to the enrollment roster and the legacy advising extract.
hop_count: 1
nodes: [/tables/registration.md, /exports/enrollment-roster.md]
tags: [lineage, dekc, onkc-fixture, synthetic]
status: active
wiki_key: lineage-registration-to-roster
truth_state: current
links:
- target: /tables/registration.md
  rel: contains
- target: /exports/enrollment-roster.md
  rel: feeds
---

# registration-to-enrollment-roster

Synthetic test data for ONKC REL-001.

## Path {#roster-path}

Registration feeds the enrollment roster. The legacy advising extract selects students whose registration status is `registered` and leaves out students on leave. This is observed query behavior, not a recorded policy.

```mermaid
flowchart LR
  n0["registration"]
  n1["enrollment-roster"]
  n0 --> n1
```
