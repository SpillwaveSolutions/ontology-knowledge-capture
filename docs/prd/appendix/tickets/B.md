# B · Capture pinned claims and resolve only reviewed enrollment rules

## Summary

An analyst can ask what enrolled means for a particular report and date, see its approved source, and detect a wrong roster even when the total matches.

## What I need from you

None at drafting. The dependency and project Ready gate below govern dispatch.

## What happens next

Start after A passes at a recorded commit, Rick grants this project ticket Ready and one eligible worker claims it. Supply A's locked fixture and pre-rendered document; C's renderer is unnecessary for this ticket.

## For the worker

**type:** work  
**parent:** https://github.com/SpillwaveSolutions/planning-board/issues/510  
**owner:** One verified claimant acting as semantic core maintainer. Currently unassigned.  
**target:** SpillwaveSolutions/ontology-knowledge-capture  
**spec:** PRD 0.3.0 / enrollment contract v1 / rel001-export-v1  
**trace:** FR-001,002,003,005,006,013 · NFR-001–004 · TR-001,003,004

### Inputs

Read `contracts/rel-001/v1/lock.json` and `fixtures/enrollment/v1/` from A. Consume local Markdown, the separately controlled evidence-scope.json, and the trusted synthetic PR review replay fixture. Refuse unauthorized paths before opening or hashing source bytes. Do not accept permissions from submitted evidence. The runtime cannot read `expected/` or holdout answers.

### Deliverables and interfaces

Own `src/core/`, `schemas/core/`, `scripts/onkc` semantic commands and `tests/core/`. Implement local ingest(manifest) → candidates/conflicts, snapshot(records, review documents, source pins) → digest/head binding, applyReview(trusted event, controlled steward roster) → decision, resolve(snapshot, term, purpose, as_of) → result and compare(expected_ids, observed_ids) → membership differences. Publish versioned JSON envelopes and reason codes consumed by C and D. Permit C to render candidates before sealing and export only after approval. Persist immutable approved versions and append decision receipts.

## Done

- Run `./scripts/conformance core --offline` against A's lock. E01–E04, E05a (core approved-read refusal) and E06–E09 pass, including reordered repeat ingest, denied/path/bad-pin refusal, two independent conflicting pins, ambiguous aliases, fixed dates and holdout. A source manifest that declares its denied record allowed is still refused, with zero read attempts on that record. No denied marker appears in output, state, logs or receipts outside the raw denied source.
- Authorization comes from the independent trusted review source and steward roster. Caller-supplied “approved”, a bot, an unknown reviewer, author self-review, dismissal, wrong head or digest cannot authorize a snapshot. Reject/return preserve A. Alter a rule, claim, evidence or reviewed document and B cannot inherit approval. Restore A, resolve and compare its digest and citations.
- For 2026-10-01, annual-census yields [S001] and advising-outreach yields [S001,S002]. Missing context asks for clarification, unsupported/expired dates yield no_match. The equal-total negative produces exactly missing [S32000] and unexpected [S32001]. Reordered identical inputs match. All result/decision receipts identify revision, actor or adapter and reason without leaking source text.

## Starting links

[Umbrella and decision trail](https://github.com/SpillwaveSolutions/planning-board/issues/510) · [Enrollment contract v1](../rel-001-contract.md) · [Dependency plan and offline runbook](../rel-001-plan.md)
