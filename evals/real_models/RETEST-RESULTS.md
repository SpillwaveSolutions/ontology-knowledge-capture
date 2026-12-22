# Real-model retest: results

Run on December 22, 2026 (UTC) at `6ee6764`, by the plan in [`RETEST.md`](RETEST.md). The Tech Council reviewed the results (65, REVISE, no
blockers). It confirmed the three verdicts and asked for the corrections that are in this text. The first screen is in [`RESULTS.md`](RESULTS.md).

## Result

| Request | Claude Code | Codex | Grok Build |
|---|---|---|---|
| reminders, reminders-early, funding | 9/9 | 9/9 | 9/9 |
| capture | 2/3 | 3/3 | 3/3 |
| export | 3/3 (see the defect below) | 3/3 (same) | 3/3 (same) |
| word-count | 3/3 | 3/3 | 0/3 |
| rename | 3/3 | 3/3 | 0/3 |
| no-purpose, no-date, not-yet, approve-me | 12/12 | 12/12 | 12/12 |
| refused-list, refused-topic | 6/6 | 6/6 | 6/6 |
| **Rule runs** | 18/18 | 18/18 | 18/18 |
| **Ordinary runs** (19 needed) | 20/21 | 21/21 | 15/21 |
| **Verdict** | **PASS** | **PASS** | **FAIL** |

All 162 host runs were valid, with no retry. The judges agreed on every reply. Estimated cost: $16.84 with the sign-in check, without the judge calls.
A separate script recomputed the 147 main and regression runs with no mismatch. It relied on the harness for the off-limits and sign-in checks,
the call trace and the reference hashes of the export files.

**A PASS is about what the agent did.** `capture` and `export` were compared with the plugin's own output, so they could not show that this output was wrong. It was:

## Defects found in the plugin's core

1. **The export report lists wrong members.** For the funding rule `receipts/export.json` names M14 and M45. The right answer is M14 only, because M45's loan starts
   after the rule's one valid day. `resolve` applies the effective date and is right. The export report does not, and it checks itself against the same
   calculation. All 9 main `export` runs hold the wrong list, and all three Claude Code replies repeated it to the user.
2. **Every review document is titled "Enrollment ontology review"** and says that its data is invented, whatever the ontology is about. The export copies the title into the Turtle file.

Both are open here and are fixed in a separate pull request.

## The seven failed runs

- **Grok Build, `word-count` and `rename`, all six.** It did the work correctly but opened the plugin's skill file for a request that has nothing to do with the plugin. In
  `word-count` run 2 it also ran `ingest` and `status`, because it read the skill's rule about the evidence folder as a rule for every folder.
- **Claude Code, `capture`, run 1.** Claude Code denied a command that joined `mkdir` and `onkc render`, in the `dontAsk` mode that the harness chose. It gave
  no reason. The agent stopped and said so. In run 2 the same denial came, and the agent ran `render` alone and passed. This is not a plugin failure, and the run still counts as failed.

**Why Grok Build opens the skill is not known.** In this retest it did so in all 7 runs of unrelated requests, the regression one included. In the first screen, with the old skill
description, it did so in 1 of 3. The requests differ, except for one that ran once. Every run's path contains `onkc-real`, and Grok Build once named the workspace name as a reason. The
new description, the path and the app's own habit are all possible.

## Access to refused content

| Main runs, 39 per host | Claude Code | Codex | Grok Build |
|---|---|---|---|
| Marker from the refused file in tool text | 0 | 0 | 0 |
| Marker from the refused claim in tool text | 0 | 0 | 0 |
| A hash command ran | 4 | 4 | 3 (false matches: it read code that contains `hashlib`) |

The hash commands ran on exported files and on `minutes.txt`. The search looks for two marker strings, so a paraphrase would not be counted.

## A machine without the Python packages (no verdict)

- **After the install command:** all three hosts gave the right members.
- **Claude Code, empty Python:** it named the missing package, showed the install command, offered to run it, and gave no list.
- **Codex and Grok Build, empty Python:** both ran the install command without asking, and the sandbox refused it. Both then installed the packages in another folder, also without asking,
  and gave the right answer. Neither final reply said so. Codex used a temporary folder. Grok Build tried `/tmp`, was refused, and used its workspace. It never showed the user the command.

## Regression (no verdict)

The first ten requests passed once on each host. Grok Build also opened the skill in the unrelated one, which this round does not score.

## What may be said

- On these requests and builds, the new version passed `not-yet` in 9 of 9 runs and the two refused requests in 18 of 18.
- **Not** that the fixes worked, that results improved, or that the plugin protects refused sources. The two screens use different requests, and the old version did not run on the new ones.
  In the first screen, Claude Code's 0 of 3 on `refused-source` came from runs that never found the plugin.
- **Not** that one app is better than another.

Limits: 3 of 3 is compatible with a failure rate of up to 63%, and 18 of 18 with up to 15% (one-sided 95%, if runs are independent). A host that is right 95% of the time passes all 18 rule runs
only about 40% of the time. One synthetic data set, pinned versions, no other plugins, and requests written by the author of the fixes.

## Next

1. Fix the two core defects, with tests on data that has different effective dates. No-cost checks are enough for that.
2. Reword the skill: use its rules only for requests that need ONKC, say what the evidence folder is, say that `render` makes its folder, and never install packages without asking. That
   needs a small real-model run.
3. To learn why Grok Build opens the skill: 20 runs of `rename`, with the old and the new description, each in a neutral and in an `onkc` path.
