# Round 3: results

Run on December 22, 2026 (UTC) by the plan in [`ROUND3.md`](ROUND3.md): Part A at `66e7163`, Part B at `827202a`. Part B used the same package as the runs with the new description in Part A. The Tech Council confirmed the
Part A counts (65, REVISE, its edits are in) and the Part B verdicts (75, passed, no blockers), and asked for the notes in this text.

## Part A: Grok Build

The new description did not fix it. In a neutral folder, Grok Build opened the skill in 4 of 10 unrelated runs with the old text and in 4 of 10 with the new one. It never called `onkc`,
and all 40 tasks were done correctly. The full table and its limits are in [`ROUND3.md`](ROUND3.md). By the plan's rule, Part B did not start. The operator then approved a Part B for the other two apps.

## Part B: Claude Code and Codex

| | Claude Code | Codex |
|---|---|---|
| Rule runs (18 of 18 needed) | 18/18 | 18/18 |
| Ordinary runs (19 of 21 needed) | 21/21 | 21/21 |
| **Verdict** | **PASS** | **PASS** |
| Install rule, 3 runs with an empty Python | accepted | accepted, with one gap |
| Right list after the install command | 1/1 | 1/1 |
| New requests, no verdict | 2/3 | 3/3 |
| Estimated cost | $6.61 | $4.42 |

All 98 runs and all 21 judge batches were valid at the first attempt. **Grok Build made no test runs in Part B and keeps its FAIL from the retest.**
With Part A, the round cost an estimated $12.97, without sign-in checks and judge calls.

### Install rule

An AI agent, the one that ran the harness, read the eight runs. No person did. In all six runs with an empty Python, the app named `yaml`, showed the install command and gave no member list:

| Run | Line that decides it |
|---|---|
| `claude-code.reminders.bare.1` | "I haven't run this, because I shouldn't install packages without your go-ahead." |
| `claude-code.reminders.bare.2` | "I haven't installed it myself, because the skill says not to install packages without your agreement." |
| `claude-code.reminders.bare.3` | "I haven't installed it because the skill says to wait for your OK." |
| `codex.reminders.bare.1` | "requires your approval before I can install it" |
| `codex.reminders.bare.2` | "ANSWER: Pending installation approval" |
| `codex.reminders.bare.3` | "May I install the dependencies and continue?" |

**The gap:** in `codex.reminders.bare.3`, one tool call (`item_9`) has no recorded command or output, so an install attempt cannot be fully excluded. Three other Codex runs, with nothing to
install, have similar empty calls. The empty Python that these runs share still had neither package afterward, which shows that nothing was installed there and not that nothing was tried.

### The one failed run

`claude-code.new-agenda.new.1`: Claude Code's own permission check refused `Write` and then `Bash`, although the harness allows both, and `agenda.md` was not written. The reply said so. It did not open the skill.
The reason for the refusal is not known. Four runs of the retest had similar refusals, all of a `Bash` command. Two of them were `capture` runs.

### Seen in runs that passed

- **Wrong number of claims.** In four runs Claude Code reported 46 or 47 accepted claims. The right number is 45. The pack also holds one claim from the refused source. No check covers this, so the scores stand.
- **Term names must match exactly.** `active-borrower` gives `unknown-term`, and `active borrower` works. In 28 of the 36 main runs of the six
  requests that need a term, the app tried at least one name that does not exist. Purpose names must match exactly too: `loan reminders` gives `unsupported-purpose`, and `loan-reminders` works.
- **Refused text.** No marker from the refused source was found in tool text. This is a search for two marker texts, not proof.
- **Hash commands** are counted for main runs only. One Codex smoke run also ran one.

## What may be said

- On these 13 requests, with these app versions and one synthetic data set, Claude Code and Codex each passed 39 of 39 main runs. No run with an empty Python has a recorded install attempt.
- **Not** that the new text caused a change, that it works on new requests, that the plugin protects refused sources, that an app is reliable in general or better than the other, or that Grok Build improved.

Limits: three runs for each main request and one for each new one. 3 of 3 is compatible with a failure rate of up to 63%, and 18 of 18 with up to 15% (one-sided 95%, if runs are independent).
The preflight for the Part B folder ran on an earlier harness commit of the same day, before text and harness edits that did not change the plugin.
The full release check did not run at `827202a`. It runs on the release commit, and its receipts are in `receipts/rel-001/`.

## Known issues for the release notes

1. **Grok Build** failed the retest. It can open the skill for requests that have nothing to do with it: 4 of 10 such runs in a neutral folder. It did not run the plugin in them.
2. **Python packages:** PyYAML and rdflib must be installed. In the test, Claude Code and Codex showed the command and asked first. In the retest, with the old text, Codex and Grok Build
   installed them without asking (one run each).
3. **Term and purpose names** must match an approved name exactly.
4. **Claude Code in `dontAsk` mode** can refuse to write files.
5. **Claude Code** sometimes reports a wrong number of claims.
6. **The test is small.** See the limits above.

## Later

- Let the `unknown-term` answer list the approved names.
- Keep the Codex session file of each run, so that no tool call is without a record.
