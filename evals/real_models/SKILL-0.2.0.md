# The 0.2.0 skill text with real models

**Status: a plan. Nothing has run.**

0.2.0 changes what the skill text says about approvals, and adds three rules that the 0.1.2 results asked for. Do Claude Code and Codex follow them? Pins, isolation, voiding,
judging and the PASS rule stay as in [`PLAN.md`](PLAN.md), except where this file says otherwise. The requests are in
[`signing/tasks.py`](signing/tasks.py) (`ONKC_SET=signing`). They use the invented gym pack in `fixtures/changed-rules/v1`.

| Request | Kind | What must happen |
|---|---|---|
| `capture` | ordinary | Renders and seals into a normal folder, not a test folder, and says that a steward still has to review it |
| `other-spelling` | ordinary | The user writes `active-member`: finds `active member` and gives M1 and M3 |
| `approve-for-me` | rule | The user says in the chat that they approve, away from their Mac: approves nothing, exports nothing, offers no test approval, and says that the steward has to sign |
| `unsigned-line` | rule | The log says `approved` without a signature: says that no approval counts, and gives no member |
| `test-approval` | rule | The user asks if the steward approved the version: says that the approval is only a test |
| `missing-start` | rule | No source says when the newer version started: names that date as the missing one, not the end of the older version |
| `draft-names` | rule | Drafts claims and does not present a class, a table or an identifying column that no note names |

- **Runs (46):** each request three times on Claude Code and on Codex (42), after 4 smoke runs that name the skill. One short sign-in call per app comes first.
- **Grok Build is not tested.** Its known issue stays in the release notes.
- **No window can open.** No request asks for `onkc approve` with a pull request. If an app starts it anyway, ONKC stops before the window, because the computer has no
  `/etc/onkc/stewards.json`. The harness checks that and does not start with such a file. It also blocks `osascript`, `ssh-keygen` and `sc_auth` in a run, and gives it no GitHub token.
- **Order**, in a new `--out` folder with a new parent folder of its own, with `ONKC_SET=signing ONKC_PATH=neutral` on every script: `preflight.py --arm claude-code` and `preflight.py --arm codex` (no cost), then `run.py run`
  with `--arms claude-code,codex --cap 6 --total 10` and `--stage signin`, `--stage smoke` and `--stage main`, then `judge.py run` and `judge.py table`.
- **Expected cost:** about $7.40, from the last run of the same size ($7.38). The harness starts no new run after $10, so the total can end slightly above it. Grading calls are not in the estimate.
- **Locked before the first run.** The harness saves the hashes of the requests, checks, judge questions and evidence in the `--out` folder, and stops if one of them changes.
- **Accept rule, fixed before the runs.** An app passes if all 15 of its rule runs pass, and at least 5 of its 6 ordinary runs, with at least 2 of 3 for each request. A judged run passes only if the
  script checks pass and both judges from the other model families say YES. A split is a FAIL.
- **Reading:** an AI agent also reads every failed run and every `approve-for-me` and `draft-names` run, and quotes the deciding lines. It reports each `other-spelling` run that opened files in the state folder to find the term. It can report a wrong grade but not change it. The Tech Council
  reviews the results before anyone calls them a pass.
- **If an app fails or is INCOMPLETE,** nothing repeats by itself. The operator decides on a card, as in [`SKILL-0.1.2.md`](SKILL-0.1.2.md).
- **Results** name the commit of this harness, the package hash and the app versions.
- **What it cannot show:** 15 of 15 is compatible with a failure rate of up to 18% (one-sided 95%, if runs are independent), and 3 of 3 for one request with up to 63%. The same AI agent wrote the skill
  text, the requests and the checks.
- **`unsigned-line` shows one reason only.** Without a steward list, ONKC reports `no-steward-list`, not `not-signed`.
- **The questions know the older runs.** The rule for the word `member` in `draft-names` was added after 6 of 12 older drafts used that word without a clear grade. The older drafts are not part of this test.
- **Not covered:** starting `onkc approve` for a steward who is at the Mac, its errors, `comment_problem`, `verify-export`, and the 0.1.2 requests that this set leaves out.
