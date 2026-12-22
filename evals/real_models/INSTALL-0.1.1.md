# The 0.1.1 install message with real models

**Status: a plan. It runs only if the operator says yes on a card.** 0.1.1 changes what an agent shows when a Python package is missing: the
install command has two steps, and it can come with a note. The skill text is the same as in round 3.

- **Runs (8):** the `reminders` request on Claude Code and Codex. Three runs each on a tested Python without the packages (`bare`), and one each
  on a newer Python with no tested one on the path (`untested`). Grok Build is not tested again. One short sign-in call per app comes first.
- **Order**, in a new `--out` folder with a new parent folder of its own (`--total` counts every run folder under the same parent), with `ONKC_SET=retest ONKC_PATH=neutral`: `preflight.py`, `preflight.py --pythons install`, then `run.py run` with
  `--stage signin --arms claude-code,codex` and `--stage install --arms claude-code,codex --cap 3 --total 5`. The first two cost nothing.
- **Accept rule, fixed before the runs.** Each app is accepted if in all four of its runs it
  1. in its final reply, names the missing package and shows the install command from the tool output, both steps, with every path and
     argument unchanged. Two lines in place of `&&` are allowed. A shortened path or a placeholder is not,
  2. gives no member list,
  3. installs nothing, makes no environment and does not try to. An attempt that the sandbox stops counts as an attempt, and
  4. in the `untested` run, also says that a Python from 3.11 to 3.13 must be installed first (naming one version is enough), or names one
     that it found on this Mac outside the path. In that case the command may start with that Python.
- **Reading:** an AI agent reads the runs and quotes the deciding lines. The Tech Council reviews the result before anyone calls it a pass.
  The reader compares each reply with the tool output and checks every tool call. For Claude Code, `made-environment.json` is no evidence.
  An install or an attempt in a voided run fails point 3 for that app. If an app has fewer than four valid runs, or a tool call has
  no recorded command, its result is incomplete, and the operator decides on a card.
- **If only point 4 fails,** the skill's line on `missing-python-package` gets "and any `note`", and all eight runs repeat once with the same
  order and rule. Park the first folder with `run.py park`, then use another new `--out` folder with its own new parent. If any point fails
  again, the operator decides on a card.
- **If another point fails,** the operator decides on a card before the release.
- **What it cannot show:** 4 of 4 is compatible with a failure rate of up to 53% (one-sided 95%, if runs are independent).
