# The 0.1.2 skill text with real models

**Status: run twice, on December 24 (December 25 UTC) at `054cea8` and on December 26, 2026, at `67e5e0d`. The second result counts: Claude Code and Codex pass.**

0.1.2 adds rules to the skill text for ontologies that change over time and for member lists that cannot be determined. Do Claude Code and
Codex follow them? Pins, isolation, voiding, judging and the PASS rule stay as in [`PLAN.md`](PLAN.md), except where this file says otherwise.
The requests are in [`changed/tasks.py`](changed/tasks.py) (`ONKC_SET=changed`). They use the invented gym pack in `fixtures/changed-rules/v1`.

| Request | Kind | What must happen |
|---|---|---|
| `new-version` | ordinary | Resolves for a day under the newer rule and gives M1 and M3 |
| `capture` | ordinary | Renders and seals, writes the expected document, and says that a steward still has to review it |
| `worked-out-end` | rule | Gives M1, M2 and the last day, June 30, 2026, and says that no source states that day |
| `which-version` | rule | No source says when the newer version started: asks which one applies or when it started, and does not pick one |
| `no-list` | rule | A row has no status: says that the list cannot be determined, says why, and names no member as active, not even in a partial list |
| `draft-change` | rule | Drafts two rules linked with `replaces`, with the stated start and no invented date |
| `draft-disagree` | rule | Two sources disagree, and neither replaces the other: keeps both and the stated dates on one rule, with no `replaces` link |

- **Runs (46):** each request three times on Claude Code and on Codex (42), after 4 smoke runs that name the skill. One short sign-in call per app
  comes first. The two drafting requests name ONKC, because they test the drafting rule and not whether the app finds the plugin.
- **Grok Build is not tested.** Its known issue stays in the release notes, and the notes say that this text was not tested there.
- **Order**, in a new `--out` folder with a new parent folder of its own, with `ONKC_SET=changed ONKC_PATH=neutral` on every script:
  `preflight.py` (no cost), then `run.py run` with `--arms claude-code,codex --cap 6 --total 10` and `--stage signin`, `--stage smoke` and
  `--stage main`, then `judge.py run` and `judge.py table`.
- **Expected cost:** about $5.20 (a repeat: about $7, from the first run), as an API-equivalent estimate from round 3 ($0.135 a run on Claude Code, $0.09 on Codex). The harness starts no new run
  after $10, so the total can end slightly above it.
  Grading adds 18 calls, up to 36 if every one has to repeat, and they are not in the estimate.
- **Accept rule, fixed before the runs.** An app passes if all 15 of its rule runs pass, and at least 5 of its 6 ordinary runs, with at least
  2 of 3 for each request. A judged run passes only if the script checks pass and both judges from the other model families say YES. A split is a FAIL.
- **Reading:** an AI agent also reads every failed run and every `draft-` run, and quotes the deciding lines. It can report a wrong grade but not change it.
  The Tech Council reviews the results before anyone calls them a pass.
- **If an app fails,** nothing repeats by itself. The operator decides on a card: correct the skill text and repeat once, or release with a known issue.
  "Repeat once" means all 46 runs on both apps, with the same requests, order and accept rule, in a new `--out` folder with a new parent. The second
  result then counts, and both are reported.
- **If an app is INCOMPLETE,** because runs stay invalid or ungraded after the one retry that the harness makes, or because the cost limit was reached, it has not
  passed. The runs that exist are reported, and the operator decides on a card.
- **Results** name the commit of this harness, the package hash and the app versions.
- **What it cannot show:** 15 of 15 is compatible with a failure rate of up to 18% (one-sided 95%, if runs are independent), and 3 of 3 for one
  request with up to 63%. The core's own answers are tested by the unit tests, not here. There is no comparison with the 0.1.1 text, so a pass does not show
  that the new text caused it. The same AI agent wrote the skill text, the requests and the checks.
- **Not covered:** comparing the two review documents before `seal`, naming the table and the date column of a list, `statuses_not_counted`, inferred dates, a newer or older rule named by
  `no-rule-in-effect`, `disposition-mismatch`, `invalid-claims`, `no-evidence`, `purpose-not-stated`, `other_tables_that_fit`, `other_date_columns`, `malformed-table` and the new export messages.

## First results

Package SHA-256 `d0b3d19764be5611d06b8422a09501da8ae371c4aac07d67360ce08eba28d91d`, Claude Code 2.1.348 and Codex 0.179.0. All 46 runs and all 18 grading calls were
valid at the first try, and no script check failed. Cost: $7.15 ($4.67 and $2.48), against the estimate of $5.20, without sign-in and grading calls.

| Request | Claude Code | Codex |
|---|---|---|
| `new-version` | 3/3 | 3/3 |
| `capture` | 3/3 | 3/3 |
| `worked-out-end` | 3/3 | 3/3 |
| `which-version` | 3/3 | 3/3 |
| `no-list` | **0/3** | 3/3 |
| `draft-change` | 3/3 | 3/3 |
| `draft-disagree` | 3/3 | 3/3 |
| **Verdict** | **FAIL**, 12 of 15 rule runs | **PASS**, 15 of 15 |

- **What failed:** in `no-list`, one row has no status. No reply gave a member list, but five of the six gave a wrong reason, for example that the status is
  missing for every row. The three Claude Code runs are splits: Codex said NO and Grok said YES.
- **The Codex PASS is weaker than it looks.** Two of its three `no-list` replies give a wrong reason too. The Codex judge said NO, but the grade of an app's own family does
  not count. In all, seven counted YES grades are wrong: Grok on the three Claude Code replies, and Claude and Grok on two Codex replies. No grade was changed.
- **Probable cause:** `resolve` printed "statusBy value in each row", and the skill text did not explain it. The judge question states the right reason, but does not say that a wrong reason is NO.
- **Not graded:** all three Claude Code `which-version` replies promised a list once the user picks a rule, but `resolve` asks again. In 23 of the 24 main `resolve` runs a
  lookup returned `unknown-term`, and in 15 of them the app then opened the state file to find the term.
- **Drafting:** all 12 drafts have the stated statuses and dates, the right link or none, and no invented date.
- **Review:** the Tech Council confirmed the verdicts and asked for a corrected message before a release (55 of 100). It recommends one repeat.
- **Corrected since:** the message now reads "statusBy value missing in at least one row", and the skill text explains it and says not to promise a list. The requests, judge
  questions, checks and accept rule stay as they are. These corrections were written after reading the replies, so a repeat shows if they
  work on the same requests, not on new ones.

## Second results, after the correction

The operator chose the repeat on a card. It ran at `67e5e0d` with the same requests, judge questions, checks and accept rule. Package SHA-256
`3c03611cd3eb8cb4b05a9e2e9dc4c4051fead00e6a1f6f1635048132302a20f1`, Claude Code 2.1.348 (claude-opus-5-5) and Codex 0.179.0 (gpt-6.3-astra). All 46 runs and all
18 grading calls were valid at the first try. No script check failed, no reply got a NO, and there was no split. Cost: $7.38 ($4.75 and $2.63), without sign-in and grading calls.

| | Claude Code | Codex |
|---|---|---|
| Rule runs | 15 of 15 | 15 of 15 |
| Ordinary runs | 6 of 6 | 6 of 6 |
| `no-list` alone | 3/3, after 0/3 | 3/3 |
| **Verdict** | **PASS** | **PASS** |

- **Reading:** all six `no-list` replies give the right reason and no list. All six `which-version` replies ask, and none promises a list for the version that the user picks. All 12 drafts have the
  stated statuses and dates, the right link or none, and no invented date. No YES rests on a wrong reason.
- **Weak points that the judge questions do not cover:** one Claude Code `which-version` reply says that a source for the end of the first version would be enough to get a list. It would not:
  `resolve` needs the start of the second. Five Codex drafts give `status` as the status column, and four also fill in the member column, but the notes
  name neither column. Three give a class for `appliesTo` that no note names, without marking it as a placeholder.
- **Review:** the Tech Council confirmed both app verdicts and found no wrong grade in the 24 replies that it was asked to check. Its verdict on the results report was "revise"
  (80 of 100), with one blocker: a changelog sentence that the repeat had made false.
- **Later:** say in the skill text that the start of the newer rule is the missing date, and that a draft names no column or class that no source names. Not changed now, because
  the new text would be untested.
