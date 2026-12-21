# ONKC implementation decisions to validate

For REL-001, the [versioned enrollment contract](rel-001-contract.md) governs. The broader options below remain future design candidates.

## TL;DR

- ONKC owns semantics and review. Source projects stay authoritative for their own evidence.
- Design format adapters around explicit fidelity, and ship one universal package with host-specific receipts.

## Evidence ingestion

| Source | Capture | Do not infer |
|---|---|---|
| DEKC | Tables, views, metrics, business objects, glossary, SQL/DAX and lineage | Existing query behavior is approved business policy |
| PRD Forge | Requirement and acceptance IDs, scenarios, language, explicit decisions | A draft requirement or unapproved scenario is current policy |
| PKC | Project glossary, glossary decisions, ADRs, rule decisions and meeting evidence | A meeting note or an ADR resolves a business disagreement |
| SAC | System concepts, boundaries, state transitions and interface contracts | Technical boundaries establish ownership of a definition |

Pin source identity, exact revision, and stable identifier or section for each imported assertion. Normalize without overwriting the originals; preserve observed, inferred and steward-approved status separately. Keep aliases and conflicts; merge only on documented identity or confirmation. Draft proposed ontology with candidate concepts, typed relationships, scoped business rules, links to source schema and tests. Maintain approvals at exact snapshot digest; effective time and business purpose are separate from publication version. Links to inaccessible sources must not disclose protected content or grant access.

## Formats and adapters

- **Native OKF**: durable review record with stable IDs, typed links and provenance. Decide where extensions live without forking the OKF envelope. User-facing Markdown and diagrams must correspond to the same version.
- **RDF**: emit a pilot profile of stable IRI concepts, typed links and documented literal mappings. Pin a serialization and fixture; reparse using an independent parser. Never silently turn a scoped rule into an unrestricted fact.
- **OWL**: emit a pilot profile of classes and properties, with explicit exclusions for axioms/inference not yet supported and a separate report for rules that are not OWL axioms. No general-purpose reasoner commitment.
- **Apache Ossie**: exchange supported analytics definitions and relationships in a pinned YAML profile. Distinguish analytics semantics from entity ontology; log what has no representation. Start with synthetic metric, dimension, and source-binding examples.
- **NVIDIA Auto-Ontology**: later adapter for permitted exported proposals; ingest as candidates, carry source revision, report unsupported elements and never auto-approve. No direct cloud access or credentials in the pilot.

For each export: identify exact approved version, target profile, mapping revision, artifact digest, and constructs preserved, transformed or unrepresentable. Default to refusing materially lossy transfer unless a permitted person opts in; keep a normalized, deterministic fidelity test. Do not dereference remote imports by default. Pin fixture IDs, names, known aliases and expected outputs at each boundary.

## Universal plugin

One semantic core and conformance suite. REL-001 hosts: Claude Code, Codex, and Grok Build; add OpenCode or other hosts after capability checks. Use existing universal-plugin conventions, with declared version, dependencies, host manifests, upgrade/rollback instructions and one offline install/resolve/export fixture per supported host. Collect a separate receipt per host; no release or marketplace submission in the work ticket. No host can silently weaken review boundaries.
