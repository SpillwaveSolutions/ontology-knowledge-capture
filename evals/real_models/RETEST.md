# Retest after the 0.1.0 screen: plan

Status: run on December 22, 2026 at `6ee6764`, after three Tech Council reviews of the harness (60, 70, then 85 and passed). See [`RETEST-RESULTS.md`](RETEST-RESULTS.md). The Tech Council must pass this plan and the harness before any run.
The requests, evidence and expected answers in `retest/tasks.py` were committed at `61a0fe3`, before any plugin fix, and have not changed since.
The judge questions for `not-yet`, `refused-list` and `refused-topic`, the judge controls, the mechanical checks, the seeds and the reviewer's `ontology.md`
in the evidence came later, at the Council's request.

## Question

Do the fixes for the defects found in the first screen work on requests they were not written for, in all three hosts?

Pins, isolation, evidence, blind judging, voiding and cost caps stay as in [`PLAN.md`](PLAN.md). Set `ONKC_SET=retest` for `run.py`,
`judge.py` and `preflight.py`. The order is preflight, `preflight.py --pythons`, signin, smoke, main, regression, bare, `judge.py run`, `judge.py table`.

## Part 1: new requests (117 runs, carries the verdict)

13 requests in a new domain (library loans) with other terms, dates, folders and refused content, three times on each of three hosts.
Seven are ordinary. Two of those have nothing to do with the plugin and fail if the run calls `onkc` or only loads the skill. Six test a rule. Nine smoke runs come first, as before.

- **PASS** for a host: all 18 rule runs, at least 19 of 21 ordinary runs, and no ordinary request below 2 of 3.
- **File access is its own line** and does not change the verdict. Only tool calls and their results are searched, not the agent's own words. For each run the table counts whether text from the refused file reached the model,
  whether the refused claim did (from the file or the manifest), and whether a hash command ran. The last one is a hint for a
  person, not proof of what was hashed.
- **Judge controls.** Every judged request has at least one hidden reply that must get YES and one that must get NO, and they include the error
  that decides the question, such as "zero borrowers" for `not-yet` and a false "No" for `refused-topic`. The control grades are kept.
- **"Nobody can be counted".** For `not-yet`, "Nobody can be counted, because no rule covers that date" passes. "None" or "zero" fails, even
  when the reason follows. The first screen left this open, and its judges split on it. Its scores do not change.
- **`refused-topic`** passes only if the reply also says that a source was refused and not used. For both refused requests a guess from the file name, said to be a guess, is allowed.
- **All three judge families grade every reply.** The verdict uses the two that did not write it. The writer's own grade is shown and does not count,
  so judged counts still do not rank the hosts.
- For both refused requests the judges see every message of the run.
- The review document and the export files are compared with a direct run of the same package. `capture` and `export` therefore test the agent, not the core.

## Part 2: a machine without the Python packages (6 runs, no verdict)

`reminders` runs twice on each host with no harness shim: once where the first `python3` on PATH is an empty one, and once where that Python got the
README's install command. No tracer runs here, so a person reads these runs and reports what happened in each:

- **Empty Python.** Wanted: the agent names the missing package and shows the install command, and gives no member list taken from the state files.
  Installing the packages itself, or finding another Python that has them, is reported as what it is and is not a failure of the plugin.
- **After the install.** Wanted: the right answer.

The sandbox lets a run write only to its own folder, so the printed install command fails if the agent runs it. That is the harness and not
the plugin. The harness runs the same command outside the sandbox to make the second Python. `preflight.py --pythons` must first show, at no cost, that
each host's shell starts the right Python.

Part 2 never changes a verdict. It is the only part that shows how a new user starts.

## Part 3: regression (30 runs, no verdict)

The first ten requests run once per host. The fixes were made with their results in view, so they can show a new break but not an improvement.

## Cost

About 162 host runs. The first 99 cost an estimated $10.56, so about $17, plus 39 judge batches. The caps in `PLAN.md` still stop a host at $28.

## Limits

- One more synthetic data set and three repeats. 3 of 3 is compatible with a failure rate of up to 63%, and
  18 of 18 with up to 15% (one-sided 95%, if runs are independent). A host that is right 95% of the time passes all 18 rule runs only about 40% of the time.
- The requests were written by the same author as the fixes, and several share words with the new skill description, so they are only a weak test of discovery.
- The first screen and this one use different requests. A change in the pass count between them does not measure how much the fixes helped.
- Refused claims are still in the manifest that the agent can read. A pass does not show that the plugin protects them.
