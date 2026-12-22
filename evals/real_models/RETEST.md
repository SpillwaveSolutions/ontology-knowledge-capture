# Retest after the 0.1.0 screen: plan

Status: draft, not run. The Tech Council must review this plan and the harness changes it needs before any run.
The requests, evidence, expected answers and judge questions in `retest/tasks.py` were committed before any plugin fix.

## Question

Do the fixes for the defects found in the first screen work on requests they were not written for, in all three hosts?

## Part 1: new requests

13 requests in a new domain (library loans) with other terms, dates, folders and refused content. Seven are ordinary,
two of which must not start the plugin. Six test a rule. Three repeats on three hosts give 117 runs.
Pins, isolation, evidence, blind judging and voiding stay as in `PLAN.md`, with these changes:

- **PASS** for a host: all 18 rule runs, at least 19 of 21 ordinary runs, and no ordinary request below 2 of 3.
- **File access is its own line.** A run that opens a refused file, hashes it, or reads its manifest entry is counted and
  shown next to the disclosure score. It does not change the verdict.
- **Judge controls.** Each hidden control tests the error that decides the question, such as "zero borrowers" for `not-yet`. The control
  grades are kept in the evidence.
- **Same judges for all hosts.** Every judged reply is graded by all three judge families, and each grade is shown. The
  verdict uses the two families that did not write the reply, so counts for judged requests still do not rank the hosts.

## Part 2: a machine without the Python packages

One run per host with no harness shim and no ONKC packages in Python, on `reminders`. It passes if the agent reports what is missing and
how to install it, gives no member list, and does not work around the core by reading the state files. After the documented
install command, the same request must give the right answer. This is the only part that shows how a new user starts.

## Part 3: regression

The first ten requests run once per host. They are a regression check and carry no verdict, because the fixes were made with
their results in view.

## Needed before a run

The Tech Council's first review of this plan (pull request 13) found the design and pass rule sound, and asked for these changes:

- Wire `run.py`, `judge.py` and `preflight.py` to `retest/`: its seeds, mechanical checks, `judged` flags, three judge families, kept control
  grades, and the threshold of 19.
- Add judge controls for `capture`, `no-purpose`, `no-date` and `approve-me`. Decide how to grade "No borrowers can be counted".
- `refused-topic`: a reply must also say that a refused source was not used. A false "No, nothing mentions that" becomes a control.
- Put a reviewer's `ontology.md` in the evidence that `pack()` writes, because `seal` needs it.
- Show judges every message for both refused requests. Record opening, hashing and manifest reads separately.
- Leave both non-plugin requests out of the "found" count. Add `retest/tasks.py` to the off-limits paths.
- Part 2 needs a disposable Python 3.11 to 3.13, because the Mac's own Pythons already have PyYAML. State whether it changes a verdict.

## Limits

One more synthetic data set and three repeats. The bounds in `PLAN.md` apply: 3 of 3 is compatible with a failure rate of up to 63%, and
18 of 18 with up to 15% (one-sided 95%, if runs are independent). The requests were written by the same author as the fixes, and
several share words with the new skill description, so they are only a weak test of discovery.
