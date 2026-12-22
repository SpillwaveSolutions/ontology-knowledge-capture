# Changelog

## 0.1.0 (2026-12-22)

First release. ONKC turns DEKC and PKC project evidence into a reviewed, versioned OKF ontology.

- **Capture:** `ingest` admits only claims that are pinned to a source and granted by a trusted scope file, and lists the refused sources. `render` writes a review document with Mermaid views. `seal` fixes a revision under a digest.
- **Review:** only a decision from a trusted review source approves a revision. No command that an agent runs approves anything. This release reads review events from a file.
- **Resolve:** answers who or what a term covers for one purpose and one date, with citations. It asks when the purpose or date is missing, and says when no rule covers the date.
- **Export:** Turtle, OWL declarations and SHACL, with a receipt for each file. A lost fact stops the export and writes nothing.
- **Apps:** Claude Code, Codex and Grok Build, from one core.

Needs Python 3.11 to 3.13 with PyYAML and rdflib. Installing the plugin does not install them: `python3 -m pip install -r requirements.txt`.

### Known issues

- **Grok Build** failed the last full test it took. It can open the skill for requests that have nothing to do with it: 4 of 10 such runs in a neutral folder. It did not run the plugin in them, and the work was correct.
- **Python packages:** in the last test, Claude Code and Codex showed the install command and asked first. With an earlier skill text, Codex and Grok Build installed them without asking (one run each). Grok Build was not tested again for this.
- **Term and purpose names** must match an approved name exactly.
- **Claude Code** in `dontAsk` mode can refuse to write files, and it sometimes reports a wrong number of claims.
- **Refused sources** are never used or printed by ONKC, but the evidence folder can still hold their text. If an agent must not see it, take it out first.

### How it was tested

- **Release check, no model cost:** contract, core and output checks, and each of the three apps installs the package and runs it against a local stand-in for the model. The receipts are in `receipts/rel-001/`.
- **Real models, three rounds, 399 test runs:** ordinary requests, requests that test a rule, and requests that have nothing to do with the plugin, on synthetic data. Scripts checked files and commands. Models that did not write the answer graded the replies.
  Each round's plan was fixed before it ran, and the Tech Council (Claude, Codex and Grok seats) reviewed each plan and each result. In round 3, the plan was changed after its first part, and the change was reviewed and disclosed.

| Round | Claude Code | Codex | Grok Build |
|---|---|---|---|
| 1, first screen | FAIL | PASS | FAIL |
| 2, retest with new requests, after fixes | PASS | PASS | FAIL |
| 3, narrower skill text | PASS (39 of 39) | PASS (39 of 39) | first part only, the problem remains |

- **What this does not show:** the rounds use different requests or repeat known ones, so they do not measure an improvement. Three runs for each request are few: 3 of 3 is compatible with a failure rate of up to 63%. Nothing was tested on real project data.
- **Cost:** an estimated $40 of plan usage for the test runs, without the grading. Details: `evals/real_models/RESULTS.md`, `RETEST-RESULTS.md` and `ROUND3-RESULTS.md`.
