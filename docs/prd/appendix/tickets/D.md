# D · Prove the enrollment workflow on three clean plugin hosts

## Summary

Rick gets one reproducible enrollment run per host and can tell exactly which host or behavior blocks the pilot.

## What I need from you

None at drafting. The dependency and project Ready gate below govern dispatch.

## What happens next

Start after A, B and C pass, the exact package and input lock are available, Rick grants this project ticket Ready, and one worker claims it. Target 2027-01-15. The operator needs offline/local native host invocation on each pinned host.

## For the worker

**type:** work  
**parent:** https://github.com/SpillwaveSolutions/planning-board/issues/510  
**owner:** One verified claimant acting as independent conformance owner. Currently unassigned.  
**target:** SpillwaveSolutions/ontology-knowledge-capture  
**spec:** PRD 0.3.0 / enrollment contract v1 / rel001-export-v1  
**trace:** FR-010 and cross-stage FR-001–006,008,012,013 · NFR-001–006 · E01–E12

### Inputs

Read A's frozen fixture/independent expected outputs, B's envelope contract, C's local package and offline tool cache. Use an isolated checkout of a single pinned implementation commit.

### Deliverables and interfaces

Own `tests/conformance/`, `scripts/conformance` host and all orchestration, `docs/offline-conformance.md` and `receipts/rel-001/<commit>/{codex,claude-code,grok-build,summary}.json`. Invoke local install, discovery and plugin command through each native host registration mechanism. Record host and tool versions, clean profile proof, input/package/source digests, native command/exit, semantic outcome digests, per-format receipt paths and differences. Keep the same semantic core for all three.

## Done

- `./scripts/conformance all --offline` runs A→B→C checks and E01–E12 including both E05a (B core read) and E05b (C export) and the holdout, restores A after rejected/returned B, exports twice and compares normalized results with independent expectations. Use a new empty profile and local install on each host, egress disabled, credentials absent. A native host activation must exercise the packaged command. Three calls to a common core executable cannot satisfy this.
- Compare all three native E06–E08 and E11 results with the expected digest and with one another. Verify separate host receipts resolve to the same implementation SHA, lock and package. Flip one expected member or output graph and require a specific failing check and nonzero exit.
- A missing binary, unsupported offline entry point, absent independent editor receipt, attempted egress, skipped host or divergent result makes the release gate fail or report blocked. Describe the specific host and step. No simulated host receipt, credentials, provider run, deployment or publication.
- A second operator can repeat the documented commands in a fresh checkout with the same locked local prerequisites, obtain canonical parity and independently inspect each receipt. Attach exact revision, commands, statuses and residual gaps for review.

## Starting links

[Umbrella and decision trail](https://github.com/SpillwaveSolutions/planning-board/issues/510) · [Enrollment contract v1](../rel-001-contract.md) · [Dependency plan and offline runbook](../rel-001-plan.md)
