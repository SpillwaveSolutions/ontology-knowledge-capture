---
type: Table
title: registration
description: Synthetic registration table for the ONKC REL-001 enrollment fixture. One row per registration.
layer: silver
fqn: enrollment.registration
tags: [table, dekc, onkc-fixture, synthetic]
status: active
wiki_key: table-enrollment-registration
truth_state: current
links:
- target: /lineage/roster.md
  rel: feeds
---

# registration

Synthetic test data for ONKC REL-001. Dates, identities and records are invented.

## Grain {#registration-grain}

One row per registration. Each row records one student, the registration status and the day that status takes effect.

| Column | Type | Meaning |
|---|---|---|
| student_id | string | Stable student ID |
| status | string | registered, on-leave or withdrawn |
| effective_date | date | Day the status takes effect |

A student can hold more than one registration row on the same day.

## Status transitions {#registration-status-lifecycle}

A registration moves from `registered` to `on-leave` when a leave of absence starts.

## Sample rows {#registration-rows}

| registration_id | student_id | status | effective_date |
|---|---|---|---|
| R001 | S001 | registered | 2026-10-01 |
| R002 | S001 | registered | 2026-10-01 |
| R003 | S002 | on-leave | 2026-10-01 |
| R004 | S003 | withdrawn | 2026-10-01 |
