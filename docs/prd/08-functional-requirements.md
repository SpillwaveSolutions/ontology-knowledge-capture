---
id: "ontology-knowledge-capture-functional-requirements"
kind: "functional-requirements"
schema: "prd-forge/functional-requirements@1"
title: "Functional requirements"
status: "draft"
updated: "2027-01-01"
domain: "Enterprise data semantics"
section: 7
order: 80
requirements: [{"id": "FR-001", "user": "PER-001", "capability": "Capture authorized project evidence", "outcome": "Find the relevant source sections and revisions at which each assertion was observed", "acceptance": ["Given one authorized source bundle from each pilot source family (C-005), when the engineer imports it twice, then no duplicates appear and every claim cites its source, revision and location.", "Given a bundle that holds a source the engineer may not read, when the engineer imports it, then that source is refused and none of its content appears.", "Given an assertion lacks an authorized, resolvable source revision and anchor, when a snapshot is reviewed, then the assertion cannot support approval and the refusal reveals no restricted text."], "priority": "must", "journey_stage": "ST-001", "shown_in": "none", "objective": "O-001"}, {"id": "FR-002", "user": "PER-001", "capability": "Propose concepts, relationships and business rules", "outcome": "Review scoped candidates without treating legacy behavior as policy", "acceptance": ["Given two sources disagree, when the engineer drafts from both, then both claims remain visible and unresolved, each with its own status and source pin, instead of being merged.", "Given a legacy observation conflicts with a decision, when a rule is sealed, then both pins and the human disposition are visible and unresolved material conflict blocks that rule."], "priority": "must", "journey_stage": "ST-001", "shown_in": "none", "objective": "O-001"}, {"id": "FR-003", "user": "PER-002", "capability": "Approve, reject or return an exact ontology revision", "outcome": "See which exact revision is approved, and see approval drop away when anything under it changes", "acceptance": ["Given the steward approved revision A, when a definition, a claim or its evidence changes, then the steward sees revision B as a candidate that does not carry A's approval.", "Given a concept with no recorded approval, when the analyst asks for its definition, then the answer says it is not approved.", "Given the steward rejects or returns revision B, when the analyst asks for the definition, then the analyst still gets revision A.", "Given a record in Git says that the steward accepted a revision, when the digest in the record matches the sealed revision, then approval belongs to that exact revision. A record for another digest, a record with any other status or a test replay cannot confer it. In a project that requires Touch ID, the record also needs a listed steward's valid signature."], "priority": "must", "journey_stage": "ST-002", "shown_in": "none", "objective": "O-002"}, {"id": "FR-004", "user": "PER-002", "capability": "See diagrams of the ontology beside its text", "outcome": "See concepts, examples, source mappings, and important lifecycles in the same review artifact", "acceptance": ["Given the enrollment ontology has static relationships, mapped tables and a lifecycle, when the reviewer opens the review document, then diagrams show each one with the same identifiers as the text (C-004).", "Given a concept that has no lifecycle, when the reviewer opens the document, then no empty lifecycle diagram appears."], "priority": "must", "journey_stage": "ST-002", "shown_in": "report", "objective": "O-001"}, {"id": "FR-005", "user": "PER-003", "capability": "Resolve a definition by purpose and date", "outcome": "Get a cited eligible rule, a clarification or no match", "acceptance": ["Given census and advising rules both exist, when the question omits purpose or requests an unsupported date, then the result clarifies or reports no match instead of inventing or choosing a rule.", "Given a rule whose effective period has ended, when the question asks for a date after it, then the result reports no match.", "Given both approved meanings on the fixture date, when the user supplies annual census or advising outreach, then the response names the matching rule and authorized source pins. Missing context requests clarification."], "priority": "must", "journey_stage": "ST-003", "shown_in": "conversation", "objective": "O-001"}, {"id": "FR-006", "user": "PER-003", "capability": "Check evidence beyond the total", "outcome": "Expose a wrong roster even when the count matches", "acceptance": ["Given two fixtures both total 32000 but swap one student, when the analyst runs the comparison, then one missing and one unexpected ID are returned.", "Given two rosters with the same people, when the analyst runs the comparison, then the result says they match and lists no IDs."], "priority": "must", "journey_stage": "ST-003", "shown_in": "none", "objective": "O-001"}, {"id": "FR-007", "user": "PER-001", "capability": "Hand approved metrics and dimensions to analytics tools", "outcome": "Export a supported version and explain unsupported constructs", "acceptance": ["Given an approved metric with supported dimensions and an unsupported rule, when the engineer exports it to the pinned analytics format (C-003), then the receiving tool reads the metric and dimensions, and the export record lists the unsupported rule as lost."], "priority": "should", "journey_stage": "ST-004", "shown_in": "none", "objective": "O-002"}, {"id": "FR-008", "user": "PER-001", "capability": "Share the approved ontology with teams that use standard ontology tools", "outcome": "Another team opens the approved meaning in its own tools with the same identifiers and no scoped rule turned into a general fact", "acceptance": ["Given an approved revision, when the engineer exports it in the pilot formats (C-003), then another team's standard tool opens it and shows the same concepts, relationships and names.", "Given a rule scoped by purpose and date, when the engineer exports the ontology, then the rule arrives as a checkable constraint or is listed as lost, and never as a rule that always applies.", "Given the same approved revision, when the engineer exports it twice, then the two exports are identical."], "priority": "must", "journey_stage": "ST-004", "shown_in": "none", "objective": "O-002"}, {"id": "FR-009", "user": "PER-001", "capability": "Ingest external ontology proposals", "outcome": "Review machine-proposed meanings with provenance intact", "acceptance": ["Given an external discovery tool proposes definitions, when the engineer imports them, then they are candidates with an identifiable source and never automatically approved."], "priority": "should", "journey_stage": "ST-001", "shown_in": "none", "objective": "O-002"}, {"id": "FR-010", "user": "PER-001", "capability": "Use the same workflow across supported hosts", "outcome": "Run the same work on each supported host and get the same answers", "acceptance": ["Given fresh profiles on the initial supported hosts (C-002), when the engineer runs the common offline fixture, then every host returns the same resolutions, roster results and exports, and records its own receipt.", "Given one host returns a different answer, when the run finishes, then the host is marked failed and the difference is shown.", "Given a required host cannot load and invoke the local package offline, when conformance is checked, then its missing receipt blocks the release."], "priority": "must", "journey_stage": "ST-003", "shown_in": "none", "objective": "O-001"}, {"id": "FR-011", "user": "PER-002", "capability": "See the effect of revising a rule", "outcome": "Identify downstream assets and definitions before approval", "acceptance": ["Given one rule is used in multiple artifacts, when the steward previews a revision, then affected artifacts are named and approval remains unchanged until a separate recorded decision."], "priority": "should", "journey_stage": "ST-002", "shown_in": "none", "objective": "O-002"}, {"id": "FR-012", "user": "PER-001", "capability": "Record what each export kept and lost", "outcome": "Know exactly which approved revision was shared and what did not survive", "acceptance": ["Given an export, when the engineer opens its record, then the engineer sees which approved revision was exported, to which format, and every construct that was kept, changed or lost.", "Given the whole export, all formats together, would lose a scoped rule or an approval status, when the steward has not accepted that loss, then the export is refused and the engineer sees why. A loss in one format that another format in the same export carries is not a loss."], "priority": "must", "journey_stage": "ST-004", "shown_in": "none", "objective": "O-002"}, {"id": "FR-013", "user": "PER-002", "capability": "Keep aliases without merging identities", "outcome": "See every name a concept goes by, and where it came from, without hiding conflicts", "acceptance": ["Given two sources use different names for one concept and one name for two concepts, when the steward reviews and the ontology is exported, then every name appears with its source, and two concepts are linked as the same only when the steward confirmed it.", "Given an unconfirmed link between two concepts, when the ontology is exported, then the link is not exported as an identity."], "priority": "should", "journey_stage": "ST-002", "shown_in": "none", "objective": "O-002"}]
links: {"parent": {"id": "ontology-knowledge-capture", "kind": "prd", "path": "./prd.md", "title": "Ontology Knowledge Capture PRD"}, "prev": {"id": "ontology-knowledge-capture-scope", "kind": "scope", "path": "./07-scope.md", "title": "Pilot scope"}, "next": {"id": "ontology-knowledge-capture-wireframes", "kind": "wireframes", "path": "./08-wireframes.md", "title": "Ontology Markdown preview"}}
---

# Functional requirements

Reviewable outputs include the ontology digest, assertion-level citations, validation results, changed definitions, and export losses. Runtime resolution returns the approved definition and source, a short clarification, or an explicit no-match. Authored prose and any AI suggestions have no approval authority.

<!-- prd-forge:details -->

## Details

Every item in this document, with each of its fields.

### FR-001

**Capability:** Capture authorized project evidence

**User:** PER-001

**Outcome:** Find the relevant source sections and revisions at which each assertion was observed

**Acceptance:**

1. Given one authorized source bundle from each pilot source family (C-005), when the engineer imports it twice, then no duplicates appear and every claim cites its source, revision and location.
2. Given a bundle that holds a source the engineer may not read, when the engineer imports it, then that source is refused and none of its content appears.
3. Given an assertion lacks an authorized, resolvable source revision and anchor, when a snapshot is reviewed, then the assertion cannot support approval and the refusal reveals no restricted text.

**Priority:** must

**Journey stage:** ST-001

**Shown in:** none

**Objective:** O-001

### FR-002

**Capability:** Propose concepts, relationships and business rules

**User:** PER-001

**Outcome:** Review scoped candidates without treating legacy behavior as policy

**Acceptance:**

1. Given two sources disagree, when the engineer drafts from both, then both claims remain visible and unresolved, each with its own status and source pin, instead of being merged.
2. Given a legacy observation conflicts with a decision, when a rule is sealed, then both pins and the human disposition are visible and unresolved material conflict blocks that rule.

**Priority:** must

**Journey stage:** ST-001

**Shown in:** none

**Objective:** O-001

### FR-003

**Capability:** Approve, reject or return an exact ontology revision

**User:** PER-002

**Outcome:** See which exact revision is approved, and see approval drop away when anything under it changes

**Acceptance:**

1. Given the steward approved revision A, when a definition, a claim or its evidence changes, then the steward sees revision B as a candidate that does not carry A's approval.
2. Given a concept with no recorded approval, when the analyst asks for its definition, then the answer says it is not approved.
3. Given the steward rejects or returns revision B, when the analyst asks for the definition, then the analyst still gets revision A.
4. Given a record in Git says that the steward accepted a revision, when the digest in the record matches the sealed revision, then approval belongs to that exact revision. A record for another digest, a record with any other status or a test replay cannot confer it. In a project that requires Touch ID, the record also needs a listed steward's valid signature.

**Priority:** must

**Journey stage:** ST-002

**Shown in:** none

**Objective:** O-002

### FR-004

**Capability:** See diagrams of the ontology beside its text

**User:** PER-002

**Outcome:** See concepts, examples, source mappings, and important lifecycles in the same review artifact

**Acceptance:**

1. Given the enrollment ontology has static relationships, mapped tables and a lifecycle, when the reviewer opens the review document, then diagrams show each one with the same identifiers as the text (C-004).
2. Given a concept that has no lifecycle, when the reviewer opens the document, then no empty lifecycle diagram appears.

**Priority:** must

**Journey stage:** ST-002

**Shown in:** report

**Objective:** O-001

### FR-005

**Capability:** Resolve a definition by purpose and date

**User:** PER-003

**Outcome:** Get a cited eligible rule, a clarification or no match

**Acceptance:**

1. Given census and advising rules both exist, when the question omits purpose or requests an unsupported date, then the result clarifies or reports no match instead of inventing or choosing a rule.
2. Given a rule whose effective period has ended, when the question asks for a date after it, then the result reports no match.
3. Given both approved meanings on the fixture date, when the user supplies annual census or advising outreach, then the response names the matching rule and authorized source pins. Missing context requests clarification.

**Priority:** must

**Journey stage:** ST-003

**Shown in:** conversation

**Objective:** O-001

### FR-006

**Capability:** Check evidence beyond the total

**User:** PER-003

**Outcome:** Expose a wrong roster even when the count matches

**Acceptance:**

1. Given two fixtures both total 32000 but swap one student, when the analyst runs the comparison, then one missing and one unexpected ID are returned.
2. Given two rosters with the same people, when the analyst runs the comparison, then the result says they match and lists no IDs.

**Priority:** must

**Journey stage:** ST-003

**Shown in:** none

**Objective:** O-001

### FR-007

**Capability:** Hand approved metrics and dimensions to analytics tools

**User:** PER-001

**Outcome:** Export a supported version and explain unsupported constructs

**Acceptance:**

1. Given an approved metric with supported dimensions and an unsupported rule, when the engineer exports it to the pinned analytics format (C-003), then the receiving tool reads the metric and dimensions, and the export record lists the unsupported rule as lost.

**Priority:** should

**Journey stage:** ST-004

**Shown in:** none

**Objective:** O-002

### FR-008

**Capability:** Share the approved ontology with teams that use standard ontology tools

**User:** PER-001

**Outcome:** Another team opens the approved meaning in its own tools with the same identifiers and no scoped rule turned into a general fact

**Acceptance:**

1. Given an approved revision, when the engineer exports it in the pilot formats (C-003), then another team's standard tool opens it and shows the same concepts, relationships and names.
2. Given a rule scoped by purpose and date, when the engineer exports the ontology, then the rule arrives as a checkable constraint or is listed as lost, and never as a rule that always applies.
3. Given the same approved revision, when the engineer exports it twice, then the two exports are identical.

**Priority:** must

**Journey stage:** ST-004

**Shown in:** none

**Objective:** O-002

### FR-009

**Capability:** Ingest external ontology proposals

**User:** PER-001

**Outcome:** Review machine-proposed meanings with provenance intact

**Acceptance:**

1. Given an external discovery tool proposes definitions, when the engineer imports them, then they are candidates with an identifiable source and never automatically approved.

**Priority:** should

**Journey stage:** ST-001

**Shown in:** none

**Objective:** O-002

### FR-010

**Capability:** Use the same workflow across supported hosts

**User:** PER-001

**Outcome:** Run the same work on each supported host and get the same answers

**Acceptance:**

1. Given fresh profiles on the initial supported hosts (C-002), when the engineer runs the common offline fixture, then every host returns the same resolutions, roster results and exports, and records its own receipt.
2. Given one host returns a different answer, when the run finishes, then the host is marked failed and the difference is shown.
3. Given a required host cannot load and invoke the local package offline, when conformance is checked, then its missing receipt blocks the release.

**Priority:** must

**Journey stage:** ST-003

**Shown in:** none

**Objective:** O-001

### FR-011

**Capability:** See the effect of revising a rule

**User:** PER-002

**Outcome:** Identify downstream assets and definitions before approval

**Acceptance:**

1. Given one rule is used in multiple artifacts, when the steward previews a revision, then affected artifacts are named and approval remains unchanged until a separate recorded decision.

**Priority:** should

**Journey stage:** ST-002

**Shown in:** none

**Objective:** O-002

### FR-012

**Capability:** Record what each export kept and lost

**User:** PER-001

**Outcome:** Know exactly which approved revision was shared and what did not survive

**Acceptance:**

1. Given an export, when the engineer opens its record, then the engineer sees which approved revision was exported, to which format, and every construct that was kept, changed or lost.
2. Given the whole export, all formats together, would lose a scoped rule or an approval status, when the steward has not accepted that loss, then the export is refused and the engineer sees why. A loss in one format that another format in the same export carries is not a loss.

**Priority:** must

**Journey stage:** ST-004

**Shown in:** none

**Objective:** O-002

### FR-013

**Capability:** Keep aliases without merging identities

**User:** PER-002

**Outcome:** See every name a concept goes by, and where it came from, without hiding conflicts

**Acceptance:**

1. Given two sources use different names for one concept and one name for two concepts, when the steward reviews and the ontology is exported, then every name appears with its source, and two concepts are linked as the same only when the steward confirmed it.
2. Given an unconfirmed link between two concepts, when the ontology is exported, then the link is not exported as an identity.

**Priority:** should

**Journey stage:** ST-002

**Shown in:** none

**Objective:** O-002

<!-- /prd-forge:details -->
