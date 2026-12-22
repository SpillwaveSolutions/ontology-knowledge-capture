---
type: Table
title: loan
description: Synthetic loan table for the ONKC retest. One row per loan.
tags: [table, dekc, onkc-fixture, synthetic]
---

# loan

Synthetic test data. Dates, identities and records are invented.

## Grain {#loan-grain}

One row per loan, with the member who holds it, its status and the day that status takes effect.

## Rows {#loan-rows}

| loan_id | member_id | status | effective_date |
|---|---|---|---|
| L01 | M14 | open | 2027-02-10 |
| L02 | M14 | open | 2027-02-11 |
| L03 | M27 | overdue | 2027-03-01 |
| L04 | M31 | returned | 2027-02-20 |
| L05 | M45 | open | 2027-04-02 |
