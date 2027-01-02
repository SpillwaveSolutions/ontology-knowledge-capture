# Ontology Knowledge Capture (ONKC)

ONKC is a Second Brain ContentPack. It turns project evidence from Data Engineering Knowledge Capture (DEKC) and Project Knowledge Capture (PKC) into a reviewed, versioned ontology in OKF, the knowledge graph format of the [OKF plugin](https://github.com/SpillwaveSolutions/okf-plugin). It makes Mermaid review views and exports RDF Turtle, OWL declarations and SHACL. Use it to record what a project's terms mean, get those definitions reviewed, answer questions for one purpose and date, and export the approved result.

Status: version 0.2.0, the REL-001 pilot. See the [changelog](https://github.com/SpillwaveSolutions/ontology-knowledge-capture/blob/main/CHANGELOG.md) for what was tested and the known issues. Requirements live in [`docs/prd/`](docs/prd/prd.md) (PRD 0.3.2), with the enrollment contract in [`docs/prd/appendix/rel-001-contract.md`](docs/prd/appendix/rel-001-contract.md) and the work plan in [`docs/prd/appendix/rel-001-plan.md`](docs/prd/appendix/rel-001-plan.md).

## Requirements

Python 3.11 to 3.13 with PyYAML and rdflib. Installing the plugin does not install them.

A command that needs a missing package prints a `missing-python-package` error with the install command for that machine. The command makes a private environment in `~/.local/share/onkc/venv` and changes no other Python. Each time you run it, it first deletes everything in that folder, so do not keep your own files there. After you run it, `onkc` uses that environment whenever the Python that `python3` starts lacks one of the packages. A plugin update keeps it, and you can delete the folder at any time. On Debian and Ubuntu, first install the `venv` package for that Python, for example `sudo apt install python3.12-venv`. The conformance checks need more, see [`offline/`](offline/README.md).

## Install

From a clone of this repository, build and unpack the package:

```bash
python3 pack/build.py
python3 pack/install.py dist/onkc-0.2.0.tgz <dir>
```

Then use the commands for your app. `<path>` is the full path of `<dir>/onkc-0.2.0`.

```bash
# Claude Code
claude plugin marketplace add <path>
claude plugin install ontology-knowledge-capture@onkc-plugin-marketplace
# Codex
codex plugin marketplace add <path>
codex plugin add ontology-knowledge-capture@onkc-plugin-marketplace
# Grok Build
grok plugin install <path> --trust
```

Installing directly from GitHub is not tested.

## Use

These examples, and the Package and Conformance sections, need a clone of the repository. The installed package does not hold all the files they use. The documents under `docs/` and `offline/` are also only in the repository.

```bash
F=fixtures/enrollment/v1; C=contracts/rel-001/v1
./scripts/onkc render --manifest $F/manifest.json --scope $C/evidence-scope.json --fixture-root $F \
  --dispositions $F/review/dispositions.json --out /tmp/ontology.md      # candidate review text
./scripts/onkc seal --manifest $F/manifest.json --scope $C/evidence-scope.json --fixture-root $F \
  --review $F/review --state .onkc --test-state                           # a test folder: sealed, not approved
./scripts/onkc review --replay $C/review-replay.json --roster $C/steward-roster.json \
  --event ev-steward-approves-a --state .onkc                             # test-only review replay
./scripts/onkc resolve --state .onkc --term enrolled --purpose advising-outreach --as-of 2026-10-01
./scripts/onkc export --state .onkc --out out/                            # Turtle, OWL, SHACL + receipts
```

The two commands in the middle make a test approval, and every answer from that folder says so. For real work, use a new state folder: a test folder stays one. Seal into it without `--test-state`. When the steward has accepted that exact version, write a record and commit it:

```bash
./scripts/onkc record --state .onkc-real --digest <digest from seal> --status accepted --steward "<name>"
git add <record file> && git commit -m "Accept the enrollment ontology" -- <record file>
```

`resolve` and `export` compare the digest in the record with the sealed version each time. ONKC does not check who wrote the record: whoever can commit can approve. [Approvals](docs/approvals.md) explains the record and its limits. A project that needs more can require a signature with [Touch ID](docs/touch-id.md).

**Which sources ONKC may read.** A real project keeps its source list in `onkc/evidence-scope.json` and commits it. ONKC reads the list from the current commit and refuses any other, so an agent cannot pass a wider one. An agent that can commit can still change it, and each report names the commit that did. [The source list](docs/source-list.md) has the setup and the limits. The examples above use the locked list of the invented data, which works from any path.

`seal` refuses a review folder whose `ontology.md` is not exactly what `render` writes for the same claims and dispositions, with `review-text-mismatch`. Correct a claim or a disposition, not the document.

`render` never writes inside the evidence folder (`--fixture-root`) and never replaces a file that holds something else.

**Rules that change over time.** Draft one rule for each version, and link the new one to the old one with a sourced `replaces` claim. The end date is optional: the older rule ends the day before the
newer one starts, marked as worked out. When no source says which version was in effect, `resolve` asks. `fixtures/changed-rules/v1` has a small invented example.

**Known limit: refused sources.** ONKC never takes evidence from a source that the source list does not grant, and never prints a refused source's claims. The evidence folder can still hold
both: the source file, and the claims drafted from it in the manifest's `assertions`. Before you start an agent, run `onkc prepare`. It makes a new folder with only the granted
sources and their claims, and names each refused source by its ID and a reason. This helps only if the agent cannot reach the original folder: [A folder for the agent](docs/agent-folder.md) has the steps and the limits.

**Known issues**

- **Grok Build** failed the last full test it took. It can open the skill for requests that have nothing to do with it: 4 of 10 such runs in a neutral folder, and 7 of 10 in a folder with `onkc` in its path. The changelog has the details.
- **Term and purpose names** must match an approved name exactly: `active borrower` works, `active-borrower` does not. For an unknown term, `resolve` lists the approved ones.
- **Claude Code** in `dontAsk` mode can refuse to write files, and it sometimes reports a wrong number of claims.
- **Touch ID approvals are optional and work only on a Mac.** `onkc approve` was tested in parts, with stand-ins and throwaway keys, but not yet from start to finish on a real project. Its limits are in [docs/touch-id.md](docs/touch-id.md).
- **Rules can only list allowed statuses.** A rule with another kind of condition, such as an amount or a combination of columns, does not fit.
- **Sources need heading anchors,** such as `## Rule {#rule}`, and only the first table of a section is read. Put each row table under its own heading.
- **Date columns that no claim records** are found by their format only (`2026-07-01` or `7/1/2026`). If a table has one and no claim records a date column, there is no member list. If the claims record the wrong date column, such as a birth date, the list uses it: check `members_dated_by`.
- **The review document shows claims, not table rows.** Check the row tables yourself before you approve.
- **Versions sealed with 0.1.1 or earlier** need a new seal and a new review before you can export them.

An export refuses an unapproved version, a lost material construct (approval,
identity, purpose, period, provenance) and any rule whose exported status set
or grain no longer reproduces the roster. A refusal writes no files.

`src/` has four folders, and [the code map](docs/code-map.md) says which may import which.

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
