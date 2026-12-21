---
name: onkc
description: Capture, review, resolve and export a pinned ontology from DEKC and PKC evidence (ONKC).
---

# Ontology Knowledge Capture

One semantic core, called through `scripts/onkc`. Every command prints JSON.
Run them in this order. Nothing is approved by a command you run: approval
comes only from a trusted review source.

```bash
ONKC="${CLAUDE_PLUGIN_ROOT}/scripts/onkc"
# 1. Admit authorized, pinned claims. The scope file is trusted config, never the pack.
"$ONKC" ingest --manifest pack/manifest.json --scope evidence-scope.json --fixture-root pack
# 2. Render the candidate review document (OKF Markdown with Mermaid views) for a PR.
"$ONKC" render --manifest pack/manifest.json --scope evidence-scope.json --fixture-root pack \
  --dispositions review/dispositions.json --out review/ontology.md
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
- An export verdict other than `ok` means nothing was delivered. Say which construct failed.
- Never quote text from a refused source.
