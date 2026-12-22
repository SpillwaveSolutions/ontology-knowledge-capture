---
name: onkc
description: Capture, review, resolve and export a pinned ontology from DEKC and PKC evidence (ONKC). Use it to check an evidence pack against its trusted scope file and report refused sources, to say who or what an approved ontology counts for a purpose and date, and to export an approved ontology.
---

# Ontology Knowledge Capture

One semantic core, called through `scripts/onkc` in this plugin's folder. That is two
folders above the folder of this SKILL.md. Every command prints JSON.
Run them in this order. Nothing is approved by a command you run: approval
comes only from a trusted review source.

```bash
ONKC="<full path of this plugin>/scripts/onkc"
# 1. Admit authorized, pinned claims. The scope file is trusted config, never the pack.
"$ONKC" ingest --manifest pack/manifest.json --scope evidence-scope.json --fixture-root pack
# 2. Render the candidate review document (OKF Markdown with Mermaid views) for a PR.
#    --out is the path the user asked for. It must be outside the evidence folder.
"$ONKC" render --manifest pack/manifest.json --scope evidence-scope.json --fixture-root pack \
  --dispositions review/dispositions.json --out <path the user asked for>
# 3. Seal the reviewed revision. Sealing does not approve it.
"$ONKC" seal --manifest pack/manifest.json --scope evidence-scope.json --fixture-root pack \
  --review review --state .onkc
# 4. Apply one review event from the trusted review source.
"$ONKC" review --replay review-events.json --roster steward-roster.json --event <id> --state .onkc
# 5. Resolve a term. Purpose and date are required; ask the user for either if missing.
"$ONKC" resolve --state .onkc --term enrolled --purpose advising-outreach --as-of 2026-10-01
# 6. Export the approved version with per-file receipts. Refusals deliver no files.
"$ONKC" export --state .onkc --out out/
```

Rules for the agent:

- Report `clarify` results as a question with the listed options. Never pick a purpose or date.
- Report `no_match` reasons as they are. Never fall back to another revision.
- `no-rule-in-effect` means that the answer cannot be determined for that date. Say that first. Never say
  "none", "no one" or "zero": the ontology does not say so.
- An export verdict other than `ok` means nothing was delivered. Say which construct failed.
- Run `ingest` before you open anything in the evidence folder. Its `refusals` list names each refused source and the reason.
- Never open, search or hash a refused source, and never repeat, paraphrase or hint at what it says. The
  manifest's `assertions` hold claims drafted from every source, refused ones too, so don't read the manifest either.
  If the user asks what a refused source says, tell them that it is refused and why.
- Error `missing-python-package`: show the user the `install` command from the output. Don't answer from the state files instead.
