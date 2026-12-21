# C · Generate review diagrams, approved ontology exports and one universal package

## Summary

A steward can inspect the enrollment model visually, and another tool can open its approved exports and see where each file preserved or lost meaning.

## What I need from you

None at drafting. The dependency and project Ready gate below govern dispatch.

## What happens next

Start after A and B pass at recorded commits, this project ticket is Ready and one worker claims it. The namespace literal and locked tool/profile versions must be available for the interoperable export gate.

## For the worker

**type:** work  
**parent:** https://github.com/SpillwaveSolutions/planning-board/issues/510  
**owner:** One verified claimant acting as contentpack and interchange maintainer. Currently unassigned.  
**target:** SpillwaveSolutions/ontology-knowledge-capture  
**spec:** PRD 0.3.0 / enrollment contract v1 / rel001-export-v1  
**trace:** FR-003,004,008,012,013 · NFR-002,004–006 · C-002–004 · TR-002

### Inputs

Consume B's candidate/read-only approved snapshot interfaces and A's profile lock, graph expectations and diagram mapping IDs. Follow the companion root plugin.json and .codex-plugin, .claude-plugin and .grok-plugin host manifest conventions.

### Deliverables and interfaces

Own `src/views/`, `src/exports/`, `pack/`, root universal plugin and host manifests, `tests/outputs/` and `./scripts/conformance outputs --offline`. Render candidate OKF Markdown before B seals its path/bytes. Export the same visible text and diagrams from the approved version. Write local output `<out>/{ontology.md,ontology.ttl,declarations.ttl,shapes.ttl,receipts/}`, plus one versioned local installable package with a single semantic core. No launch of a live agent.

## Done

- E10 renders concept, object, lifecycle and schema/ER diagrams from the same snapshot as the text. Parse/render each with the pinned offline renderer and check node, relation, mapping and example IDs against expected sets. Variant without lifecycle emits no empty state view. Changing reviewed Markdown invalidates the binding.
- E05b refuses export of edited candidate B with no files delivered. E11: RDFLib and Oxigraph independently parse the files and agree with the locked canonical graph. Protégé opens declarations.ttl offline and shows expected classes/properties, with evidence at the exact file digest. The allowlist excludes unrestricted enrollment rules and inferred identity. SHACL passes the valid focus and reports the expected missing-field violation on the invalid focus.
- Emit one mapping/loss receipt per file. Compare every source construct against receipt rows and actual target terms. If another file carries an omitted construct, the per-file loss stays visible. Check that exported rule resources preserve the two exact inclusion status sets and distinct-student grain. Re-evaluate the small roster from those scoped descriptions. Mutate the last mapping for a status or the grain while purpose/date survive and require a specific failure. Refuse unapproved or materially lossy bundles by default with no deliverable output. Two exports of the same revision have identical canonical graphs, artifact bytes and deterministic receipt payloads.
- The single package embeds B's core and three thin host entry points, carries one version and digest and installs from local files. `./scripts/conformance outputs --offline` exits 0 only for all checks above with linked independent tool evidence. Host receipts belong to D.

## Starting links

[Umbrella and decision trail](https://github.com/SpillwaveSolutions/planning-board/issues/510) · [Enrollment contract v1](../rel-001-contract.md) · [Dependency plan and offline runbook](../rel-001-plan.md)
