# REL-001 enrollment contract v1 (ticket A)

This directory and `fixtures/enrollment/v1/` lock the synthetic inputs and the independently computed answers that every REL-001 implementation is checked against. Spec: [`docs/prd/appendix/rel-001-contract.md`](../../../docs/prd/appendix/rel-001-contract.md).

| File | Role | Who reads it |
|---|---|---|
| `schema.json` | Shared JSON Schemas: manifest, claim, record, disposition, snapshot manifest, review event, evidence scope, resolve result | Implementation and tests |
| `evidence-scope.json` | Trusted grants for `data-engineer-01`. Only an exact match on family, source ID, root, path, revision and anchor allows a read. A manifest can't grant itself access. | Runtime (trusted config) |
| `steward-roster.json`, `review-replay.json` | Test-only synthetic PR history and steward roster for the offline review adapter. They verify behavior and can't approve a real artifact. | Runtime (trusted config) |
| `profiles.json` | Export profile `rel001-export-v1`: namespace, IRI rule, per-file allowlists, material constructs | Exporters |
| `lock.json` | Fixed ULIDs, revision digests, rules for claim and conflict IDs, roster hashes, tool pins, runtime versus oracle-only paths, and a SHA-256 inventory of every contract, fixture and offline file except itself | `./scripts/conformance contracts` |
| `oracle/` | The independent generator (`build_contract.py`) and its own RFC 8785 JCS. It never imports `src/`. | Fixture maintainer only |

## Fixture layout

- `fixtures/enrollment/v1/manifest.json`: revision A (the demonstration path). `revisions/b/` is the edited revision B (census bytes changed). `holdout/` is the held-back advising decision that ends on 2026-12-15.
- `sources/{dekc,pkc}/`: hand-authored OKF Markdown with explicit heading anchors such as `## Decision {#census-rule}`. `pkc/decisions/restricted.md` holds the denied marker and has no grant.
- `review/`: the minimal pre-rendered review document and the steward's conflict dispositions for each revision.
- `expected/`: oracle answers (ingest, snapshot digests, review outcomes, resolve cases, roster, views, export graphs, construct inventory, fidelity mutations, JCS vectors). The runtime must never read this tree.

## Regenerate

Only the fixture maintainer regenerates, and every regeneration is a new lock revision with reruns downstream:

```sh
python3 contracts/rel-001/v1/oracle/build_contract.py
./scripts/conformance contracts --offline
```

## Open gates

- **Q-011 namespace.** Decided by Rick on 2026-12-21: `https://ns.spillwave.com/onkc/`, a separate ns host that does not resolve during the pilot. The lock, profile and expected graphs use it.
- **Tool pins.** The exact Protégé 5.6 patch and the three host builds are open. `--release` fails with `pin-open` until tickets C and D record them.
