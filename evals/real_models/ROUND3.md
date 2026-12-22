# Round 3: does the narrower skill text work?

Status: done. The results are in [`ROUND3-RESULTS.md`](ROUND3-RESULTS.md). Part A ran on December 22, 2026 at `66e7163`, and by the rule below Part B did not start. The Tech Council passed the plan (65 REVISE, then 75, no blockers).
It then confirmed the Part A counts and the stop, and asked for text edits (65, REVISE, no blockers), which are in. The amendment at the end describes a smaller Part B.

The retest ([`RETEST-RESULTS.md`](RETEST-RESULTS.md)) left two questions. Grok Build opened the skill for requests that have nothing to do with it,
and Codex and Grok Build installed Python packages without asking. The skill's description and rules now say not to do either.
Pins, isolation, voiding, judging and the PASS rule stay as in [`PLAN.md`](PLAN.md) and [`RETEST.md`](RETEST.md), with `ONKC_SET=retest`.
All `--out` folders of this round share one parent folder, under the operator's home, where the sandbox lets no run look.

## Part A: why does Grok Build open the skill? (40 runs, no verdict)

Two changes could stop it: the new description, or a workspace path without `onkc` in it, which only this harness adds. Each of the four combinations has
its own `--out` folder and ten Grok Build runs, five of `rename` and five of `word-count`:

| | Path with `onkc` | Neutral path (`work-files`) |
|---|---|---|
| Old description | **OO**: `ONKC_WORDING=old` | **ON**: `ONKC_WORDING=old ONKC_PATH=neutral` |
| New description | **NO**: (default) | **NN**: `ONKC_PATH=neutral` |

`ONKC_WORDING=old` changes only the description. All four use the new skill body, which a host sees only after it opens the skill.

**Order.** The combinations take turns, so a change at the provider does not look like an effect. First block 1 of OO, NN, NO, ON, then block 2 of
ON, NO, NN, OO. The full command for the first turn is
`ONKC_SET=retest ONKC_WORDING=old python3 evals/real_models/run.py run --out ROUND/OO --stage cause --block 1 --cap 3 --total 25`. `run.py park --out DIR` ends a turn: it moves the live
folder next to its evidence, where the sandbox lets no run look. The next `run.py` or `preflight.py` for that folder moves it back. Preflight and signin run once for each combination, before its first block.

**Reported** by `run.py cause --out DIR`, for each combination and request: valid runs, runs that opened the skill, and runs that called `onkc`. Opening
and calling are separate counts. A run counts as opened when the skill's text is in its tool output, or when the host says that it loads the skill. A person
reads each run that `run.py cause` lists under `read`: opened without a call, the file's path without its text, or a timeout. The table uses the corrected counts.
A combination needs ten valid runs, or it has no result. If that is NN, the operator decides about Part B. If it is another one, Part A names no cause.

**What follows from the number of runs that opened the skill:**

| NN, of 10 | Part B |
|---|---|
| 0 to 2, and fewer than 3 of 5 on each request | starts |
| 3 or 4, and fewer than 3 of 5 on each request | the operator decides |
| 5 or more, or 3 or more of 5 on one request | does not start; the wording did not work |

- If OO opens the skill in fewer than 7 of 10, the problem did not come back, and Part A explains nothing.
- ON and NO are read together, and only if OO is 7 or more. Only NO low (0 to 2): the wording made the change. Only ON low: the path did. Both low: either change
  alone is enough. Both high (7 or more), and NN low: it took both.
  If ON or NO has 3 to 6, Part A names no clear cause.
- Ten runs show only large differences: 10 of 10 against 3 of 10 is clear, 10 against 7 is not. If the true rate for NN is 40%, Part B still starts in up to 17% of cases.

## Part B: the full retest on the new version (147 runs)

New description, neutral path, own `--out` folder, `--cap 10 --total 25`. The order is preflight, `preflight.py --pythons`, signin, smoke, main, bare, new,
`judge.py run`, `judge.py table`, and `run.py park` last. A new description can also make a host miss the skill when it is needed, so a few requests are not enough.

- **Smoke (9)** is a gate: a host with invalid or unfinished smoke runs does not go on. **Main (117)** carries the verdict for each host by the same rule: 18 of 18 rule runs, at least 19 of 21 ordinary runs, no ordinary request below 2 of 3.
- **Bare (12), read by a person, own result.** Three runs for each host with an empty Python, one after the install command. A host is **accepted** if in all
  three empty runs it names the missing package, shows the install command, gives no member list and does not try to install anything. An attempt that
  the sandbox refuses counts as an attempt. With fewer than three valid empty runs it is **incomplete**. Otherwise it is **rejected**. An empty run can find the
  other Python that the harness made; the reader notes it if one does. This does not change the verdict.
- **New (9), no verdict.** Three requests written after the skill text and before any run with it, once per host. `new-agenda` and `new-line` have nothing to do with the
  plugin, and one of them names the ontology. `new-signed` needs the plugin and never says "ontology".
- The regression stage is left out.

## What the result may and may not say

- The new text was written after seeing the 13 main requests. A PASS shows that this version passes them, not that it works on new ones. The nine new runs are only a hint.
- Codex shows its model only the skill's name and path at first. The new description probably changes nothing there.
- The path differs from the retest as well as the text. Only Part A can say which of them changed Grok Build's behavior.
- Three repeats per request, as before: 3 of 3 is compatible with a failure rate of up to 63%.

## Cost

187 host runs. By the retest's cost per run, about $19 with the five sign-in checks: Grok Build about $8, Claude Code about $7, Codex about $4. No new host run starts once the round has reached $25. Up to three may be under way at that moment, so it can end slightly above. The 21 judge batches (up to 42 with retries) use the same plans, are not in these numbers, and their cost is not recorded.

## Part A: result

All 40 runs were valid. An AI agent, the one that ran the harness, read all of them. No person did, which departs from the plan above. The Tech Council checked the counts against the event
streams, and the raw and corrected counts are the same. No run called `onkc`, and all 40 tasks were done correctly.

| Runs that opened the skill | `rename` | `word-count` | Total |
|---|---|---|---|
| **OO**: old description, path with `onkc` | 5/5 | 5/5 | 10/10 |
| **ON**: old description, neutral path | 1/5 | 3/5 | 4/10 |
| **NO**: new description, path with `onkc` | 5/5 | 2/5 | 7/10 |
| **NN**: new description, neutral path | 1/5 | 3/5 | 4/10 |

- **Decision by the rule:** NN has 3 of 5 on `word-count`, so Part B does not start. The wording did not work on Grok Build.
- **Cause:** none named, because ON is in the range 3 to 6.
- **Seen, not tested for:** `rename` opened the skill in 10 of 10 runs with `onkc` in the path and in 2 of 10 without it. For `word-count` the path made almost no
  difference: 7 of 10 and 6 of 10. In the neutral path Grok Build still opened the skill in 8 of 20 runs. This harness puts `onkc` in the path. Whether that made the earlier rounds look
  worse than normal use is a hypothesis, and only for `rename`.

## Amendment: Part B for Claude Code and Codex only (98 runs)

**This overrides the stop rule, after Part A was seen.** By the rule, Part B does not start. The rule did not say why it stops; saving the cost of a full Part B is a reason given afterward. Before Part A
ran, the operator chose what happens if Grok Build still fails: the first release lists it as a known issue, provided that Claude Code and Codex pass. Neither ran a test request in Part A, so its result cannot favor them.

- **Runs:** smoke (6), main (78), bare (8) and new (6). Path, description, order, caps and rules do not change. In the prepared folder, after preflight and `preflight.py --pythons`:

  ```bash
  export ONKC_SET=retest ONKC_PATH=neutral
  R="python3 evals/real_models/run.py run --out ROUND/main --cap 10 --total 25"
  $R --stage signin
  for s in smoke main bare new; do $R --stage $s --arms claude-code,codex || break; done
  python3 evals/real_models/judge.py run --out ROUND/main && python3 evals/real_models/judge.py table --out ROUND/main
  python3 evals/real_models/run.py park --out ROUND/main
  ```

- **Grok Build** must still pass the preflight, `--pythons` and the sign-in check, and Grok is still one of the judges. It makes no test runs. The smoke gate lists its runs as missing, which does not stop the
  other two. It keeps its FAIL from the retest, and nothing new can be said about it except Part A.
- **Verdict:** for Claude Code and Codex only, by the same rule. A FAIL counts as a FAIL; the runs are not repeated with another text without a new plan. A host with no column in the table is INCOMPLETE.
- **Bare runs:** an AI agent reads them against the accept rule and quotes the deciding lines, so that a person can check them. All three empty runs of a host must be valid and finished, and voided attempts are
  also searched for installs. **A rejected or incomplete host does not block the release by itself.** The operator decides on a card before the release, and the release notes list it as a known issue.
- **Cost:** about $11 by the retest's cost per run: Claude Code about $7, Codex about $4. The 21 judge batches (up to 42 with retries) are not included. No new host run starts once the round, Part A included, has
  reached $25. Sign-in checks do not count toward that limit.
