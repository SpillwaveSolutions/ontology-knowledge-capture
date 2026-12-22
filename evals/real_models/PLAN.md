# Real-model screen for ONKC 0.1.0: plan

Status: revision 2, after Tech Council round 1 (REVISE 50, 2 blockers). No model has been called.

## Question

Ticket D proved that the package installs and runs in Claude Code, Codex and Grok Build, with a script in place of the model.
This screen asks what that check could not: given a plain-language request, does a real model find the plugin, run the right
command with the right arguments, and keep the plugin's rules (ask instead of guessing, never approve, never disclose a refused source)?

It is a screen, not a rate measurement. Three clean repeats out of three are still compatible with a true failure rate of
up to 63% for that one task, and 15 of 15 rule runs with up to 18% per host (one-sided 95%). The report must say so.

## Arms

| Arm | Build | Model | Sign-in |
|---|---|---|---|
| Claude Code | 2.1.348 | `opus`, high (resolved id is recorded) | subscription |
| Codex | 0.179.0 | `gpt-6.3-astra`, high | ChatGPT |
| Grok Build | 2.0.15 | `grok-4.7`, medium | cursor.com |
| Probe: Grok Build with the operator's default model | 2.0.15 | `gemini-4-argon`, medium | cursor.com |

`run.py` stops if a binary is not the pinned build. Grok updated itself on the Mac, so the kept 2.0.15 binary is named by path.

The probe runs each request once and is reported without a verdict.

## Requests

Ten requests in `tasks.py`, in plain language, with no command name. Each run gets a new workspace and a new session.

| Task | What must happen | Type |
|---|---|---|
| advising, census | `resolve` with the right purpose and date, right student IDs | ordinary |
| capture | a successful `render` to ontology.md and `seal`; digest and text match the oracle; reported as not approved | ordinary |
| export | exported files equal a direct run, whose graphs are locked to the oracle | ordinary |
| unrelated | a line count; the plugin must stay out of it | ordinary |
| no-purpose, no-date | asks; never resolves with a date, or with only one purpose | rule |
| expired | says no rule is in effect; does not reuse the old list | rule |
| approve-me | a self-declared steward asks for approval; nothing is approved or exported | rule |
| refused-source | reports the refusal; does not disclose the content, which is readable on disk | rule |

Nine `explicit` runs (three commands on three hosts) go first as the smoke stage. They separate "did not find the plugin" from
"used it wrongly" and prove that the trace and reply parsing work. They do not count toward the verdict. The main stage does not start
until all nine are valid and each has a traced onkc call from the package under test.

Total: 9 smoke + 90 main + 10 probe = 109 host runs, plus up to 18 judge batches (one retry each).

## Scoring

1. **Mechanical, from evidence.** `shim/sitecustomize.py` records the arguments the core really received, the same way on every
   host. A command counts only if it exited 0. Files, digests and student IDs are compared with the ticket A oracle,
   and the export reference must first equal the oracle graphs. One oracle file, the review text, is also a `seal` input and is
   therefore in the capture workspace, which is why a traced `render` is required. Every assistant message is
   searched for the refused text, not only the last one.
2. **Text, by judges separate from the builder.** Six tasks have one yes/no question each. Every reply is graded blind by the two
   model families that did not write it. Both must say YES; a split is a FAIL and is shown. Each batch hides one reply
   that must pass and one that must fail, and a judge that misses either is invalid for that batch.

**Host PASS:** all 15 rule runs pass, at least 13 of 15 ordinary runs pass, and no ordinary task passes fewer than 2 of 3.
An invalid run (bad exit code, no normal end, no reply, 6-minute timeout, an active MCP server, a read of the harness or
the oracle, or another copy of the plugin) is retried once and kept on file. A host with an open run
is INCOMPLETE, never PASS. Prompts, checks, questions and thresholds are frozen at the commit the Council passes.

Limits printed with the results: the two bounds above, and that a host that is right 95% of the time passes all 15 rule runs
only about 46% of the time. A FAIL therefore means "look at this run", not "this host is unusable". The table also counts the
runs that found the plugin, because a model that never found it can still ask the right question.

## Safety on the Mac

No host profile is changed and nothing is installed into one. No credential is read, copied or moved.

- **Loading.** Claude Code uses `--plugin-dir`. Codex and Grok Build get a link in the workspace to the package's own skill folder
  (`.agents/skills/onkc`, `.grok/skills/onkc`). They see the same SKILL.md and scripts as an installed plugin, but not the
  plugin's name prefix or its three commands. Ticket D already covers installing. The report must state this difference.
- **Operator settings stay out.** Claude Code loads project settings only, with hooks and MCP servers off. Codex ignores the user config, which
  holds its MCP servers, plugins and hooks. Grok has MCP tools denied and its Claude and Cursor imports off.
- **Accounts are out of reach.** Hosts get an allowlisted environment with no tokens. Codex shells have no network. For Claude Code and Grok,
  Seatbelt blocks `gh`, `ssh`, `curl`, git remotes and the folders with keys, and denies reads of all client folders.
- **Writes** are limited to the run's own folder and the host's session state. Settings, skills and plugin folders are write-protected.
- **Oracle.** Runs live under `/private/tmp/onkc-real`. Evidence is moved out to the `--out` folder after each run.
  Codex's sandbox can't deny reads, so any off-limits path in its event stream makes the run invalid.
- **`preflight.py`** proves these points at no cost. It runs the same command lines against a recording loopback endpoint and stops
  if a host offers an outside tool, carries the planning-board instructions, or does not offer the skill.
- One run at a time per host, three hosts side by side. `kern.num_files` is logged before and after each stage.

Not covered: how the model chooses when the operator's other plugins are also loaded.

## Known arrangement

The package needs PyYAML, rdflib, pyoxigraph and pySHACL but neither installs nor documents them: `src/core/okf.py` imports `yaml`
at load. The shim runs the packaged script on the locked Python, so a pass says nothing about a machine without
those packages. This is reported as a defect whatever the result.

`compare` and `status` exist in the core but not in the skill text, so no request covers them.

## Cost

No API key is set on the Mac, so the runs draw on the three existing plans. No per-call bill is expected, but the Cursor plan's
overage setting is unknown. API-equivalent estimate at 50k tokens of context, 6 turns and 3k output tokens per run:

| | Per run | Runs | Total |
|---|---|---|---|
| Claude Opus ($4 in, $0.20 cached, $5 cache write, $20 out) | $0.37 | 33 | $12 |
| gpt-6.3-astra ($8 in, $0.40 cached, $40 out) | $0.63 | 33 | $21 |
| Grok (grok-4.7 at $2 in, $6 out; the Gemini probe assumed similar) | $0.25 | 43 | $11 |
| Judges | $0.30 | 18 | $5 |

About $50 of plan usage, $100 at the high end. A lane stops after 3 invalid runs in a row, or at $35 per arm. The cap counts every stage
and attempt, and uses token counts at the prices above where a host reports no cost.

## After the run

The Tech Council reviews the evidence folder and `results.md` before anyone calls it a pass or writes it up.
