# The 0.1.2 skill text with real models

**Status: planned, not run.** It needs a Tech Council review of this plan first, and then the operator's yes on the cost.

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
- **Expected cost:** about $5.20, as an API-equivalent estimate from round 3 ($0.135 a run on Claude Code, $0.09 on Codex). The harness starts no new run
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
