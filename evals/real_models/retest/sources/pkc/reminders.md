---
type: DecisionRecord
title: Who gets loan reminders
status: accepted
tags: [decision, onkc-fixture, synthetic]
---

# Who gets loan reminders

## Decision {#reminder-rule}

For loan reminders, a member is an active borrower when they hold a loan with status `open` or `overdue` as of the date supplied. Count each member once. The rule applies from 2027-02-01 through 2027-05-31.
