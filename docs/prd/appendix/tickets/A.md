# A · Lock the synthetic enrollment inputs and expected results

## Summary

Any implementation tool should be able to check the same two source bundles and independently know which results are right.

## What I need from you

Rick or the repository administrator confirms issue access. Rick supplies or confirms the literal Spillwave namespace before the contract lock is accepted.

## What happens next

Start after target repository and issue access, Rick’s project Ready, and a verified single claim. Due 2026-12-29 for D-001/D-002 and Q-002. The literal namespace decision can proceed concurrently, but it must be recorded before the final lock passes.

## For the worker

**type:** work  
**parent:** https://github.com/SpillwaveSolutions/planning-board/issues/510  
**owner:** One verified claimant acting as contract and fixture maintainer. Currently unassigned.  
**target:** SpillwaveSolutions/ontology-knowledge-capture  
**spec:** PRD 0.3.0 / enrollment contract v1 / rel001-export-v1  
**trace:** D-001, D-002, Q-002, Q-011 · FR-001–006,008,010,012,013 as test oracles

### Inputs

Use PRD 0.3.0, enrollment contract v1, and the two pinned companion format examples in that contract. Treat #510 as the umbrella. The held-back case stays in the same enrollment domain.

### Deliverables and interfaces

Own `contracts/rel-001/v1/{schema.json,lock.json,profiles.json,evidence-scope.json}`, `fixtures/enrollment/v1/{manifest.json,sources/,expected/,review/,holdout/}`, `offline/README.md`, toolchain lock and the `contracts` command of `./scripts/conformance`. Set a stable dispatcher interface so later owners can add their stage without replacing earlier commands. Record how to provision exact offline dependencies and independent tools from a local cache. Deliver byte inventories, deterministic roster ID recipe or files, pre-authored expected maps/graphs, minimal pre-rendered Markdown and approval digest vectors, separately controlled evidence grants and synthetic steward/PR history, plus versions/checksums and licensing or local prerequisites for the offline tool bundle. Store expected outputs outside runtime input paths. Record the literal base as Rick’s decision or leave the namespace gate visibly open.

## Done

- A clean offline run verifies every manifest entry, fixed ULID and expected digest. Fail a tampered byte, missing anchor and path escape. Set a denied source's incoming permission to allow and verify it still has no read grant. Define canonical expected graph terms for scoped inclusion status sets and distinct-student grain. The only source families are DEKC and PKC, and a held-back altered end date has an independent oracle.
- Two legitimate fixture revisions have distinct pins. Include registered duplicate S001, on-leave S002, withdrawn S003, the restricted marker, conflicting advising claims, equal 32,000-set pair with missing S32000/unexpected S32001 and an identical reordered control. Include success, return, reject, unauthorized and stale review events bound to the matching PR head.
- The lock pins RDF 1.1 Turtle/SKOS, OWL 2 declaration allowlist, SHACL 1.0 profile, two independent parsers, canonicalizer, SHACL validator, Mermaid renderer, Protégé and three host build identifiers. It records the approved non-resolving namespace literal. Missing pins or an input whose hash drifts cause a named failure; an unapproved placeholder cannot pass the release contract.
- From a clean checkout with the declared runtime and verified local cache, run `./scripts/conformance contracts --offline`. It exits 0 for the locked fixture and proves the supplied negative vectors fail for their expected reasons. No dependency download.

## Starting links

[Umbrella and decision trail](https://github.com/SpillwaveSolutions/planning-board/issues/510) · [Enrollment contract v1](../rel-001-contract.md) · [Dependency plan and offline runbook](../rel-001-plan.md)
