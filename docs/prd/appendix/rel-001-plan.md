# Implementation plan · REL-001 · PRD 0.3.0

A steward reviewing the annual-census answer must be able to trace each assertion to its source, approve exactly what they read, and get a different answer for advising outreach when the evidence calls for it. The release gate is one synthetic enrollment workflow exercised offline on all three hosts. Target **January 15, 2027**.

## Work order and handoff

| Order | One accountable role per ticket | Takes as input | Hands off when |
| --- | --- | --- | --- |
| [A · Contract and fixtures](tickets/A.md) | Contract and fixture maintainer | [Enrollment contract v1](rel-001-contract.md), companion format examples and owner namespace decision | Fixed fixture bytes, independent answer vectors, schema/profile/tool locks and reproducible local prerequisites pass the contracts check by Dec 29. |
| [B · Ingest, review and resolve](tickets/B.md) | Semantic core maintainer | A's fixture commit and pre-rendered sample review document | Versioned core interfaces pass E01–E04, E05a and E06–E09 including exact human-review replay, conflict disposition, roster and restoration. |
| [C · Views, exports and package](tickets/C.md) | ContentPack and interchange maintainer | B's stable core interfaces and A's expectations | Deterministic review document, three independently checked local exports and receipts plus a single installable package pass E05b and E10–E11. |
| [D · End-to-end conformance](tickets/D.md) | Independent conformance owner | A's original oracles, B's core and C's package at pinned revisions | All twelve cases pass, with separate clean Codex, Claude Code and Grok Build receipts. |

Only one worker claims each ticket. #510 coordinates this sequence. Its Ready label does not transfer to a child or make the old four-source body the release contract. Freeze the dependency SHA and evidence links before each handoff. A owns shared schemas and oracles. B consumes them and seals a supplied document. C renders before sealing and exports after approval. D exercises native installations and owns the final comparison. Corrections to contract v1 require a recorded new lock revision, regenerated independent expectations and reruns of affected stages.

### Decisions and entry conditions

| Decision or dependency | Decider and checkpoint | Observable clearance |
| --- | --- | --- |
| Project destination and permission | Rick or org repository administrator, by Dec 22, 2026 (planning checkpoint) | Exact target visible to filer with issues enabled and issue-write authority. Search matching open and closed issues before filing once. Grant access to an existing repo or provision the designated repo if confirmed absent. |
| Exact URI (Q-011) | Rick for Spillwave, Dec 22, 2026 | Record the literal HTTPS base, delimiter and stable ID concatenation, with no public resolution during pilot. A placeholder is only for local vectors. |
| Fixtures and profile/tool pins (D-001/D-002/Q-002) | A claimant accountable, with companion maintainers for source conventions and plugin maintainer for pins, Dec 29, 2026 | Commit versioned pack bytes, holdout, oracle inventory, lock and independent parse/shape/editor tool versions. Check local native host invocation paths. File any unavailable host as a named risk to D. |
| Acceptance of each build ticket | Rick applies project Ready under board rules, then one eligible claimant | Independently inspect pinned predecessor evidence. A downstream Ready label alone cannot clear missing inputs. |
| Non-synthetic pilot owner / baseline (Q-003/Q-004) | Rick / pilot lead, Jan 8, 2027 | Record separately. Neither gates the synthetic workflow. |
| Ossie spec pin (Q-008) | Plugin maintainer, Jan 15, 2027 | REL-002 gate only. |

### Running a future implementation offline

These commands specify the implementation handoff. There is no ONKC executable in this planning revision. A establishes the `scripts/conformance` interface and an offline cache inventory. B, C and D supply their stage runners. Workers must publish required OS/runtime versions, hashes of distributable offline inputs and exact preinstalled prerequisites for binaries that cannot be redistributed. An offline cache may sit outside the checkout. Never silently install dependencies from a network.

From an already available local mirror, substitute the reviewed implementation commit, local mirror and verified offline cache. Use a **new, empty** checkout path. The operating-system sandbox or isolated VM must deny egress and withhold credentials before running checks. The runner creates temporary per-host profiles with the host's native profile setting. Keep the operator's ordinary home and host configuration untouched.

```sh
git clone --no-local "$ONKC_LOCAL_MIRROR" onkc-clean
cd onkc-clean
git checkout --detach "$ONKC_IMPLEMENTATION_COMMIT"
git status --porcelain
export ONKC_OFFLINE_CACHE="/path/to/verified/local-cache"
./scripts/conformance contracts --offline
./scripts/conformance core --offline
./scripts/conformance outputs --offline
./scripts/conformance host codex --offline
./scripts/conformance host claude-code --offline
./scripts/conformance host grok-build --offline
./scripts/conformance all --offline
```

Entry requires an empty git status, the locked host/runtime prerequisites and the cache inventory. On missing prerequisites, name the exact binary/input and exit nonzero. The aggregate command runs the entire gate in fresh profiles and emits a summary linking per-case, per-host, parse, SHACL and editor evidence. Local editor opening can be separately witnessed offline against the artifact digest and imported as evidence. Runtime must check it matches the version and digest. A missing receipt keeps D open. Compare reproducible semantic fields and artifact bytes apart from host observations and timestamps.

### Dispatch location

The planning-board AGENTS rule “Where tickets live” puts single-project work in the target repository and links all filed URLs once on its originating board ticket. #510 remains the umbrella. A–D are paste-ready issue drafts even when the destination is inaccessible. Their relative links work inside this handoff. When filing, replace local document links with an authorized immutable spec reference or provide the handoff alongside the ticket and identify its revision. Replace dependency letters with actual issue links. Verify the created issue bodies and the single origin link-back. Preserve all claims and protected labels.

[Scope decision](https://github.com/SpillwaveSolutions/planning-board/issues/510#issuecomment-7852738885) · [Candidate drafting and PR approval](https://github.com/SpillwaveSolutions/planning-board/issues/510#issuecomment-7852764851) · [Repository, namespace ownership and target](https://github.com/SpillwaveSolutions/planning-board/issues/510#issuecomment-7853238861)
