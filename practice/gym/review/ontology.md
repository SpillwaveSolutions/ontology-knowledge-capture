# Gym ontology review

Each value ends with its source, such as [S1], except in the overview table of rules and in the diagrams. The list of sources is at the end. "inferred" means that the source does not say it in so many words.

## Terms

### Membership

- ID: `01MCCCCCCC0000000000000002`
- Name: Membership [S3]
- Definition: One row per membership, with its status and the day that status takes effect. [S3]
- Concept record, which adds nothing to this: `01MCCCCCCC0000000000000003` [S3]

## Scoped rules

| ID | Rule | Purpose | Valid from | Valid to | Allowed status | Distinct by |
|---|---|---|---|---|---|---|
| `01MCCCCCCC0000000000000007` | Report members, first version | monthly-report | 2026-01-01 | 2026-06-30 (worked out) | active, paused | member id |
| `01MCCCCCCC0000000000000008` | Report members, second version | monthly-report | 2026-07-01 | open | active | member id |
| `01MCCCCCCC0000000000000009` | Newsletter members, first version | newsletter | 2026-02-01 | not stated | active | member id |
| `01MCCCCCCC0000000000000010` | Newsletter members, second version | newsletter | not stated | open | active, paused | member id |
| `01MCCCCCCC0000000000000011` | Locker fees | locker-fees | 2026-03-01 | 2026-12-31 | active | member id |

### Report members, first version

- ID: `01MCCCCCCC0000000000000007`
- Name: Report members, first version [S7]
- Definition: The report counts a member whose status is active or paused. [S7]
- Other name: active member [S7]
- Purpose: monthly-report [S7]
- Replaced by: Report members, second version [S6]
- Valid from: 2026-01-01 [S7]
- Valid to: 2026-06-30 (worked out: the day before Report members, second version starts [S6])
- Applies to: Membership [S7]
- Status column: status [S7]
- Allowed status: active, paused [S7]
- Counted once by: member id [S7]

### Report members, second version

- ID: `01MCCCCCCC0000000000000008`
- Name: Report members, second version [S6]
- Definition: The report counts a member only when their status is active. [S6]
- Other name: active member [S6]
- Purpose: monthly-report [S6]
- Replaces: Report members, first version [S6]
- Valid from: 2026-07-01 [S6]
- Valid to: not stated, so in effect until a newer version replaces it
- Applies to: Membership [S6]
- Status column: status [S6]
- Allowed status: active [S6]
- Counted once by: member id [S6]

### Newsletter members, first version

- ID: `01MCCCCCCC0000000000000009`
- Name: Newsletter members, first version [S5]
- Definition: The newsletter goes to members whose status is active. [S5]
- Other name: active member [S5]
- Purpose: newsletter [S5]
- Replaced by: Newsletter members, second version [S4]
- Valid from: 2026-02-01 [S5]
- Valid to: not stated: replaced by Newsletter members, second version, and the sources do not settle when
- Applies to: Membership [S5]
- Status column: status [S5]
- Allowed status: active [S5]
- Counted once by: member id [S5]

### Newsletter members, second version

- ID: `01MCCCCCCC0000000000000010`
- Name: Newsletter members, second version [S4]
- Definition: The newsletter goes to members whose status is active or paused. [S4]
- Other name: active member [S4]
- Purpose: newsletter [S4]
- Replaces: Newsletter members, first version [S4]
- Valid from: not stated
- Valid to: not stated, so in effect until a newer version replaces it
- Applies to: Membership [S4]
- Status column: status [S4]
- Allowed status: active, paused [S4]
- Counted once by: member id [S4]

### Locker fees

- ID: `01MCCCCCCC0000000000000011`
- Name: Locker fees [S2]
- Definition: Locker fees apply to a member whose status is active. [S2]
- Other name: active member [S2]
- Purpose: locker-fees [S2]
- Valid from: 2026-03-01 [S2]
- Valid to: 2026-12-31 [S2]
- Applies to: Membership [S2]
- Status column: status [S2]
- Allowed status: active [S2]
- Counted once by: member id [S2]

## Changed rules

Each entry is one decision: did the new version replace the old one, and is the new version right?

### Report members, second version replaces Report members, first version

- Source of the change: [S6]

|  | Old version | New version |
|---|---|---|
| ID | `01MCCCCCCC0000000000000007` | `01MCCCCCCC0000000000000008` |
| Name | Report members, first version [S7] | Report members, second version [S6] |
| Definition | The report counts a member whose status is active or paused. [S7] | The report counts a member only when their status is active. [S6] |
| Valid from | 2026-01-01 [S7] | 2026-07-01 [S6] |
| Valid to | 2026-06-30 (worked out: the day before Report members, second version starts [S6]) | not stated, so in effect until a newer version replaces it |
| Allowed status | active, paused [S7] | active [S6] |

The same in both: Other name, Purpose, Applies to, Status column, Counted once by.

### Newsletter members, second version replaces Newsletter members, first version

- Source of the change: [S4]
- When: the sources do not settle when the new version starts. `resolve` asks about a date that this leaves open.

|  | Old version | New version |
|---|---|---|
| ID | `01MCCCCCCC0000000000000009` | `01MCCCCCCC0000000000000010` |
| Name | Newsletter members, first version [S5] | Newsletter members, second version [S4] |
| Definition | The newsletter goes to members whose status is active. [S5] | The newsletter goes to members whose status is active or paused. [S4] |
| Valid from | 2026-02-01 [S5] | not stated |
| Valid to | not stated: replaced by Newsletter members, second version, and the sources do not settle when | not stated, so in effect until a newer version replaces it |
| Allowed status | active [S5] | active, paused [S4] |

The same in both: Other name, Purpose, Applies to, Status column, Counted once by.

## Conflicts and dispositions

- `cg_6c46d139c3eeddf9` on Locker fees (`01MCCCCCCC0000000000000011`), Allowed status (allowedStatus): The decision is the policy. The front desk note is a habit.
  - Credited `clm_03291e9e69871a2ef9e84150`: active [S2]
  - Excluded `clm_cfd9d007404b49529699aaf2`: active, paused [S1]

## Columns

| ID | Name | Belongs to | Column | Type | At least | At most | More |
|---|---|---|---|---|---|---|---|
| `01MCCCCCCC0000000000000004` | member id [S3] | Membership [S3] | membership.member_id [S3] | xsd:string [S3] | 1 [S3] | 1 [S3] |  |
| `01MCCCCCCC0000000000000005` | status [S3] | Membership [S3] | membership.status [S3] | xsd:string [S3] | 1 [S3] | 1 [S3] |  |
| `01MCCCCCCC0000000000000006` | effective date [S3] | Membership [S3] | membership.effective_date [S3] | xsd:date [S3] | 1 [S3] | 1 [S3] |  |

## Concept view

```mermaid
classDiagram
    class n_01MCCCCCCC0000000000000002["Membership"]
    class n_01MCCCCCCC0000000000000007["Report members, first version"]
    class n_01MCCCCCCC0000000000000008["Report members, second version"]
    class n_01MCCCCCCC0000000000000009["Newsletter members, first version"]
    class n_01MCCCCCCC0000000000000010["Newsletter members, second version"]
    class n_01MCCCCCCC0000000000000011["Locker fees"]
    n_01MCCCCCCC0000000000000007 ..> n_01MCCCCCCC0000000000000002 : applies to
    n_01MCCCCCCC0000000000000008 ..> n_01MCCCCCCC0000000000000002 : applies to
    n_01MCCCCCCC0000000000000008 ..> n_01MCCCCCCC0000000000000007 : replaces
    n_01MCCCCCCC0000000000000009 ..> n_01MCCCCCCC0000000000000002 : applies to
    n_01MCCCCCCC0000000000000010 ..> n_01MCCCCCCC0000000000000002 : applies to
    n_01MCCCCCCC0000000000000010 ..> n_01MCCCCCCC0000000000000009 : replaces
    n_01MCCCCCCC0000000000000011 ..> n_01MCCCCCCC0000000000000002 : applies to
```

## Schema view

```mermaid
erDiagram
    MEMBERSHIP {
        string member_id
        string status
        date effective_date
    }
```

## Sources

- S1: `pkc:lockers-b` (PKC), file `lockers-b.md`, section `locker-desk`, revision `11039790a0d9`, dated 2026-04-02 (`date`)
- S2: `pkc:lockers-a` (PKC), file `lockers-a.md`, section `locker-rule`, revision `87311b56b8ba`, dated 2026-03-01 (`date`)
- S3: `dekc:membership` (DEKC), file `membership.md`, section `membership-grain`, revision `1826c2d18fec`, date not stated
- S4: `pkc:newsletter-change` (PKC), file `newsletter-change.md`, section `newsletter-change`, revision `1d3b6cffd5d2`, date not stated
- S5: `pkc:newsletter` (PKC), file `newsletter.md`, section `newsletter-rule`, revision `e3efbd3272c0`, dated 2026-01-05 (`date`)
- S6: `pkc:report-change` (PKC), file `report-change.md`, section `report-change`, revision `f46c1eb36b6f`, dated 2026-06-15 (`decided`)
- S7: `pkc:report` (PKC), file `report.md`, section `report-rule`, revision `8e2552cc20b1`, dated 2025-12-10 (`date`)
