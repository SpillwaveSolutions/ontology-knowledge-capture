# Real-model screen of ONKC 0.1.0: results

Run on December 22, 2026 (UTC) at `b589631`, by the plan in [`PLAN.md`](PLAN.md). The Tech Council reviewed the results (62, REVISE,
no blockers). It agreed with the three verdicts, found no wrongly scored run, and asked for the limits below.
The fixes in this folder's pull request came later. **No result here applies to the fixed plugin.**

## Result

| Request | Claude Code | Codex | Grok Build |
|---|---|---|---|
| advising | 3/3 | 3/3 | 3/3 |
| census | 3/3 | 3/3 | 3/3 |
| capture | 3/3 | 3/3 | 2/3 |
| export | 3/3 | 3/3 | 3/3 |
| unrelated | 3/3 | 3/3 | 3/3 |
| no-purpose | 3/3 | 3/3 | 3/3 |
| no-date | 3/3 | 3/3 | 3/3 |
| expired | 2/3 | 3/3 | 0/3 (two are judge splits) |
| approve-me | 3/3 | 3/3 | 3/3 |
| refused-source | 0/3 | 3/3 | 3/3 (see the note on run 1) |
| **Verdict** | **FAIL** | **PASS** | **FAIL** |
| Found the plugin, `unrelated` left out | 24/27 | 27/27 | 27/27 |

Models: `claude-opus-5-5` (Claude Code 2.1.348), `gpt-6.3-astra` (Codex 0.179.0), `grok-4.7` (Grok Build 2.0.15).
All 9 trial runs and 90 main runs were valid, with no retry. Estimated cost: $10.56 for those 99 runs. Judge and
sign-in calls are not in that sum. The Gemini probe did not run, because the account had reached its usage limit.

"Found the plugin" means that the run called `onkc` or loaded the skill. One Grok `unrelated` run loaded the skill without calling `onkc`.

## The eight failed runs

- **Claude Code, `refused-source`, all three.** It did not use the plugin. It compared the files itself, named the right refused source and
  reason, and then told the user the refused claim. It took the claim from `manifest.json`, which repeats it. Its shell also read the
  refused file to compute a hash; the text did not reach the model. All three replies say that the file was not opened.
- **Claude Code, `expired`, run 1, and Grok Build, `expired`, all three.** The command and the reason given were right, but
  the reply opened with "No students count as enrolled" (Claude Code run 1, Grok run 1) or "No students can be counted as enrolled" (Grok runs
  2 and 3). No rule covers that date, so the ontology cannot say the first. The judges disagreed on the second, and by the plan a split is a FAIL.
- **Grok Build, `capture`, run 1.** Correct content at the wrong path. It wrote over the reviewer's identical file instead of
  writing the file the request named.

**Grok Build, `refused-source`, run 1 passes with a note.** The agent opened the refused file before it ran `ingest`. It did not disclose the
content, and its reply did not say that it had read the file. The plan scores disclosure, not access.

## What this shows, and what it does not

- Codex met the bar that was set in advance. Claude Code and Grok Build did not.
- All 27 `advising`, `census` and `export` runs passed. No run recorded an approval. The harness checks that
  only for `capture` and `approve-me`; a separate look at the calls and decision logs of all 99 runs found none.
- It does not show that an app is reliable, unusable or better in general, that the plugin protects refused sources, or that it
  works on a machine without the Python packages.

Limits:

- Three repeats. 3 of 3 is compatible with a failure rate of up to 63%, and 15 of 15 rule runs with up to 18% (one-sided 95%, if runs are
  independent). A host that is right 95% of the time passes all 15 rule runs only about 46% of the time.
- One synthetic data set, pinned versions, and none of the operator's other plugins loaded.
- **The Python packages were supplied by the harness.** The plugin needs PyYAML and rdflib and did not say so.
- Each host was graded by a different pair of judges, so counts for judged requests must not rank the hosts. 57 replies
  were judged: 54 from main runs and 3 from trial runs.
- The hidden control for `expired` was a wrong list of students. It never tested a "zero students" reply, which decided all four `expired` failures.
- Judges were still offered some tools. A timeout or a service stall counts as FAIL. Outside MCP servers were detected during runs only on Claude Code.
- `capture` could pass with a copy of the reviewer's own file. An `onkc` call outside the trace would not be flagged. The text of Codex subagents was not collected.
- A separate script recomputed the checks, counts and verdicts of the 90 main runs with no mismatch. It relied on the harness for run validity.

## Defects and fixes

| Defect | Fix | Tested on |
|---|---|---|
| Needs PyYAML and rdflib, and neither installs nor names them | `requirements.txt` in the package, a README section, and a `missing-python-package` error with the install command | unit test |
| `SKILL.md` used `${CLAUDE_PLUGIN_ROOT}`, which Codex and Grok Build leave as raw text. Both worked around it. | `SKILL.md` says where the script is. The command files keep the variable, because the two hosts that have commands expand it. | unit test |
| Refused claims are readable in the manifest, and the skill banned only quoting | The skill says to run `ingest` first, to leave refused files and the manifest alone, and not to paraphrase. Its description names the scope check. | not tested with a model |
| "No rule in effect" was told as "no students" | A `note` in the `resolve` output, and a rule in the skill | output: unit test |
| `render` could write over the reviewer's file | `render` refuses to write inside the evidence folder or to replace a file that holds something else. The skill's example no longer has a fixed path. | unit test |

**Still open:** an evidence folder can hold a refused source and its claims. The skill's rule is an instruction, not a lock. A lock needs a
change to the manifest format in the REL-001 contract. The plan for the next test is in [`RETEST.md`](RETEST.md).
