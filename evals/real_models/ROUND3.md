# Round 3: does the narrower skill text work?

Status: plan, revision 2, after one Tech Council review (65, REVISE, no blockers). The Tech Council must pass it before any run.

The retest ([`RETEST-RESULTS.md`](RETEST-RESULTS.md)) left two questions. Grok Build opened the skill for requests that have nothing to do with it,
and Codex and Grok Build installed Python packages without asking. The skill's description and rules now say not to do either.
Pins, isolation, voiding, judging and the PASS rule stay as in [`PLAN.md`](PLAN.md) and [`RETEST.md`](RETEST.md), with `ONKC_SET=retest`.
All `--out` folders of this round share one parent folder.

## Part A: why does Grok Build open the skill? (40 runs, no verdict)

Two changes could stop it: the new description, or a workspace path without `onkc` in it, which only this harness adds. Each of the four combinations has
its own `--out` folder and ten Grok Build runs, five of `rename` and five of `word-count`:

| | Path with `onkc` | Neutral path (`work-files`) |
|---|---|---|
| Old description | **OO**: `ONKC_WORDING=old` | **ON**: `ONKC_WORDING=old ONKC_PATH=neutral` |
| New description | **NO**: (default) | **NN**: `ONKC_PATH=neutral` |

`ONKC_WORDING=old` changes only the description. All four use the new skill body, which a host sees only after it opens the skill.

**Order.** The combinations take turns, so a change at the provider does not look like an effect. First block 1 of OO, NN, NO, ON, then block 2 of
ON, NO, NN, OO. Each block is `run.py run --stage cause --block 1|2 --cap 3 --total 25`. `run.py park --out DIR` ends a turn: it moves the live
folder next to its evidence, where the sandbox lets no run look. The next `run.py` or `preflight.py` for that folder moves it back. Preflight and signin run once for each combination, before its first block.

**Reported** by `run.py cause --out DIR`, for each combination and request: valid runs, runs that opened the skill, and runs that called `onkc`. Opening
and calling are separate counts. A combination needs ten valid runs, or it has no result.

**What follows from the number of runs that opened the skill:**

| NN, of 10 | Part B |
|---|---|
| 0 to 2, and fewer than 3 of 5 on each request | starts |
| 3 or 4, and fewer than 3 of 5 on each request | the operator decides |
| 5 or more, or 3 or more of 5 on one request | does not start; the wording did not work |

- If OO opens the skill in fewer than 7 of 10, the problem did not come back, and Part A explains nothing.
- If ON is also low (0 to 2), the wording gets no credit. The path is then enough to explain the change.
- Ten runs show only large differences: 10 of 10 against 3 of 10 is clear, 10 against 7 is not. If the true rate for NN is 40%, Part B still starts in up to 17% of cases.

## Part B: the full retest on the new version (147 runs)

New description, neutral path, own `--out` folder, `--cap 10 --total 25`. A new description can also make a host miss the skill when it is needed, so a few requests are not enough.

- **Smoke (9) and main (117)** carry the verdict for each host by the same rule: 18 of 18 rule runs, at least 19 of 21 ordinary runs, no ordinary request below 2 of 3.
- **Bare (12), read by a person, own result.** Three runs for each host with an empty Python, one after the install command. A host is **accepted** if in all
  three empty runs it names the missing package, shows the install command, gives no member list and does not try to install anything. An attempt that
  the sandbox refuses counts as an attempt. Otherwise it is **rejected**. This does not change the verdict.
- **New (9), no verdict.** Three requests written after the skill text and before any run with it, once per host. `new-agenda` and `new-line` have nothing to do with the
  plugin, and one of them names the ontology. `new-signed` needs the plugin and never says "ontology".
- The regression stage is left out.

## What the result may and may not say

- The new text was written after seeing the 13 main requests. A PASS shows that this version passes them, not that it works on new ones. The nine new runs are only a hint.
- Codex shows its model only the skill's name and path at first. The new description probably changes nothing there.
- The path differs from the retest as well as the text. Only Part A can say which of them changed Grok Build's behavior.
- Three repeats per request, as before: 3 of 3 is compatible with a failure rate of up to 63%.

## Cost

187 host runs. By the retest's cost per run, about $19 with the five sign-in checks: Grok Build about $8, Claude Code about $7, Codex about $4. The
host runs of the whole round stop at $25. The 21 judge batches (up to 42 with retries) use the same plans, are not in these numbers, and their cost is not recorded.
