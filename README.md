# Ontology Knowledge Capture (ONKC)

ONKC is a Second Brain ContentPack that turns DEKC and PKC project evidence into a reviewed, versioned OKF ontology, with Mermaid review views and RDF Turtle, OWL declaration and SHACL exports.

Status: version 0.1.0, the REL-001 pilot. See the [changelog](https://github.com/SpillwaveSolutions/ontology-knowledge-capture/blob/main/CHANGELOG.md) for what was tested and the known issues. Requirements live in [`docs/prd/`](docs/prd/prd.md) (PRD 0.3.0), with the enrollment contract in [`docs/prd/appendix/rel-001-contract.md`](docs/prd/appendix/rel-001-contract.md) and the work plan in [`docs/prd/appendix/rel-001-plan.md`](docs/prd/appendix/rel-001-plan.md).

Umbrella ticket: SpillwaveSolutions/planning-board#510.

## Requirements

Python 3.11 to 3.13 with PyYAML and rdflib, in the Python that `python3` starts:

```bash
python3 -m pip install -r requirements.txt
```

Installing the plugin does not install them. A command that needs a missing one prints a `missing-python-package`
error with the install command for that machine. The conformance checks need more, see [`offline/`](offline/README.md).

## Use

```bash
F=fixtures/enrollment/v1; C=contracts/rel-001/v1
./scripts/onkc render --manifest $F/manifest.json --scope $C/evidence-scope.json --fixture-root $F \
  --dispositions $F/review/dispositions.json --out /tmp/ontology.md      # candidate review text
./scripts/onkc seal --manifest $F/manifest.json --scope $C/evidence-scope.json --fixture-root $F \
  --review $F/review --state .onkc                                        # sealed, not approved
./scripts/onkc review --replay $C/review-replay.json --roster $C/steward-roster.json \
  --event ev-steward-approves-a --state .onkc                             # test-only review replay
./scripts/onkc resolve --state .onkc --term enrolled --purpose advising-outreach --as-of 2026-10-01
./scripts/onkc export --state .onkc --out out/                            # Turtle, OWL, SHACL + receipts
```

`render` never writes inside the evidence folder (`--fixture-root`) and never replaces a file that holds something else.

**Known limit: refused sources.** ONKC never takes evidence from a source that the scope does not grant, and never prints a refused source's claims. The evidence folder can still hold
both: the source file, and the claims drafted from it in the manifest's `assertions`. The skill tells an agent to leave them alone,
but that is an instruction and not a lock. If an agent must not see the content, take it out of the folder first.

**Known issues in 0.1.0**

- **Grok Build** can open the skill for requests that have nothing to do with it. It did so in 4 of 10 such test runs. It did not run the plugin in them, and it did the work correctly.
- **Term and purpose names** must match an approved name exactly: `active borrower` works, `active-borrower` does not.
- **Claude Code** in `dontAsk` mode can refuse to write files, and it sometimes reports a wrong number of claims.

An export refuses an unapproved version, a lost material construct (approval,
identity, purpose, period, provenance) and any rule whose exported status set
or grain no longer reproduces the roster. A refusal writes no files.

## Package

`python3 pack/build.py` writes a reproducible `dist/onkc-<version>.tgz` with one
core (`src/`) and the Claude Code, Codex and Grok Build entry points.
`python3 pack/install.py dist/onkc-<version>.tgz <dir>` installs it from the
local file and verifies every file digest.

## Conformance

```bash
./scripts/conformance contracts --offline   # A: contract lock
./scripts/conformance core --offline        # B: E01-E09 core cases
ONKC_MMDC=<mmdc 12.2.0> ./scripts/conformance outputs --offline   # C: E10, E05b, E11, package
```

The Protégé offline open of `declarations.ttl` is workstation evidence, recorded
at `evidence/protege/<declarations sha256>.json`; until it exists the outputs
stage reports it as pending (exit 3).
