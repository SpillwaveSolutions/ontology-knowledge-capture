# Round 3: does the narrower skill text work?

Status: plan. The Tech Council must pass it before any run, and the operator must approve the cost.

The retest ([`RETEST-RESULTS.md`](RETEST-RESULTS.md)) left two questions. Grok Build opened the skill for requests that have nothing to do with it,
and Codex and Grok Build installed Python packages without asking. The skill's description and rules now say not to do either.
Pins, isolation, voiding, judging and the PASS rule stay as in [`PLAN.md`](PLAN.md) and [`RETEST.md`](RETEST.md), with `ONKC_SET=retest`.

## Part A: why does Grok Build open the skill? (40 runs, no verdict)

Two changes could stop it: the new description, or a workspace path without `onkc` in it, which only this harness adds. Each of the four combinations gets
its own `--out` folder and ten Grok Build runs, five of `rename` and five of `word-count`:

| | Path with `onkc` | Neutral path |
|---|---|---|
| Old description | `ONKC_WORDING=old` | `ONKC_WORDING=old ONKC_PATH=neutral` |
| New description | (default) | `ONKC_PATH=neutral` |

`ONKC_WORDING=old` changes only the description. All four use the new skill body, which a host sees only after it opens the skill. The order for each is
preflight, signin, `--stage cause`. Reported for each combination: runs that opened the skill, and runs that called `onkc`.

With ten runs, only large differences show: 10 of 10 against 3 of 10 is clear, 10 against 7 is not. The combinations run one after another, so a change at the provider in between would be mistaken for an effect.

**Rule before Part B.** If the new description in the neutral path opens the skill in 5 or more of 10 runs, Part B does not start. The wording did not work, and
the operator decides what comes next.

## Part B: the full retest on the new version (132 runs, carries the verdict)

Smoke (9), main (117) and bare (6), all three hosts, new description, `ONKC_PATH=neutral`. A new description can also make a host miss the skill when it
is needed, so the small set of requests is not enough. The regression stage is left out.

- **Verdict** for each host by the same rule: 18 of 18 rule runs, at least 19 of 21 ordinary runs, no ordinary request below 2 of 3.
- **Bare**, read by a person: wanted is that the agent shows the install command and installs nothing without a yes.

## What the result may and may not say

- The new text was written after seeing these 13 requests. A PASS shows that this version passes them. It does not show that it works on new ones.
- The path differs from the retest as well as the text. Only Part A can say which of them changed Grok Build's behavior.
- Three repeats per request, as before: 3 of 3 is compatible with a failure rate of up to 63%.

## Cost

About 172 host runs and 27 judge batches. The retest's 162 runs cost an estimated $16.84 without the judges, so about $15 to $25.
