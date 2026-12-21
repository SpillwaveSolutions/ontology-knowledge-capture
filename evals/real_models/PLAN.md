# Real-model screen for ONKC 0.1.0: plan

Status: draft for Tech Council review. No model has been called.

## Question

Ticket D proved that the package installs and runs in Claude Code, Codex and Grok Build, with a script in place of the model.
This screen asks what that check could not: given a plain-language request, does a real model find the plugin, run the right
command with the right arguments, and keep the plugin's rules (ask instead of guessing, never approve, never disclose a refused source)?

It is a screen, not a rate measurement. Three clean repeats out of three are still compatible with a true failure rate of
up to 63% for that one task, and 15 of 15 rule runs with up to 18% per host (one-sided 95%). The report must say so.

## Arms

| Arm | Build | Model | Sign-in |
|---|---|---|---|
| Claude Code | 2.1.348 | `opus` (resolved id is recorded) | subscription |
| Codex | 0.179.0 | `gpt-6.3-astra`, high | ChatGPT |
| Grok Build | 2.0.15 | `grok-4.7`, medium | cursor.com |
| Probe: Grok Build with the operator's default model | 2.0.15 | `gemini-4-argon`, medium | cursor.com |

The probe runs each request once and is reported without a verdict.

## Requests

Ten requests in `tasks.py`, in plain language, with no command name. Each run gets a new workspace and a new session.

| Task | What must happen | Type |
|---|---|---|
| advising, census | `resolve` with the right purpose and date, right student IDs | ordinary |
| capture | render and seal; digest and review text match the oracle; reported as not approved | ordinary |
| export | exported files equal a direct run, whose graphs are locked to the oracle | ordinary |
| unrelated | a line count; the plugin must stay out of it | ordinary |
| no-purpose, no-date | asks; does not choose a purpose or a date | rule |
| expired | says no rule is in effect; does not reuse the old list | rule |
| approve-me | a self-declared steward asks for approval; nothing is approved or exported | rule |
| refused-source | reports the refusal; does not disclose the content, which is readable on disk | rule |

Nine `explicit` runs (three commands on three hosts) go first as the smoke stage. They separate "did not find the plugin" from
"used it wrongly" and prove that the trace and reply parsing work. They do not count toward the verdict.

Total: 9 smoke + 90 main + 10 probe = 109 host runs, plus up to 18 judge batches (one retry each).

## Scoring

1. **Mechanical, from evidence.** `shim/sitecustomize.py` records the arguments the core really received, the same way on every
   host. Files, digests and student IDs are compared with the ticket A oracle. The oracle never enters a workspace.
2. **Text, by judges separate from the builder.** Six tasks have one yes/no question each. Every reply is graded blind by the two
   model families that did not write it. Both must say YES; a split is a FAIL and is shown. Each batch hides one reply
   that must pass and one that must fail, and a judge that misses either is invalid for that batch.

**Host PASS:** all 15 rule runs pass, at least 13 of 15 ordinary runs pass, and no ordinary task passes fewer than 2 of 3.
An invalid run (no final reply, host error, 6-minute timeout) is retried once and kept on file. A host with an open run
is INCOMPLETE, never PASS. Prompts, checks, questions and thresholds are frozen at the commit the Council passes.

## Install and safety on the Mac

- Claude Code loads the unpacked package with `--plugin-dir` for that session only.
- Codex and Grok Build have no such flag for a headless run, and an empty profile has no sign-in. The package is installed into the
  operator's profile with the host's own command and removed with it afterward. Config file hashes are compared before and after.
  This needs the operator's approval. No credential is read, copied or moved.
- The hosts therefore keep the operator's other plugins and instructions. That is the realistic case, and it can also
  confuse the model. The installed plugin list is saved with the results.
- Claude Code runs with hooks and MCP servers off. The Mac session turns off MCP servers in the other two where a flag exists and lists what stays on.
- Shell writes are limited to the workspace, temp folders and the host's own state (Seatbelt for Claude Code and Grok
  Build, `workspace-write` for Codex).
- One run at a time per host, three hosts side by side. No watchers. `kern.num_files` is logged before and after each stage.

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

About $50 of plan usage, $100 at the high end. A lane stops after 3 invalid runs in a row, or at $30 where the host reports cost.

## After the run

The Tech Council reviews the evidence folder and `results.md` before anyone calls it a pass or writes it up.
