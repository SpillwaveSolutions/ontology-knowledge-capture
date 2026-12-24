# Enrollment ontology review

Synthetic ONKC REL-001 fixture. Every identity, date and record here is invented test data.

Each value ends with its source, such as [S1], except in the overview table of rules and in the diagrams. The list of sources is at the end. "inferred" means that the source does not say it in so many words.

## Terms

### Student

- ID: `01MAAYBR01M1A69Q7NJD6HZAHA`
- Name: Student [S3 inferred]
- Definition: A person identified by a stable student ID. [S3 inferred]
- Concept record, which adds nothing to this: `01MAAYBR02HMNZGN9EW5M083M0` [S3 inferred]

### Registration

- ID: `01MAAYBR03NSAYFEXTJVJW04A7`
- Name: Registration [S3]
- Definition: One row per registration of a student, with its status and the day that status takes effect. [S3]
- Status change: registered to on-leave, when leave starts [S5]
- Concept record, which adds nothing to this: `01MAAYBR04S0NEM1SN9XJ8A84S` [S3]

## Scoped rules

| ID | Rule | Purpose | Valid from | Valid to | Allowed status | Distinct by |
|---|---|---|---|---|---|---|
| `01MAAYBR09W7D973DH25R87091` | Annual census enrollment | annual-census | 2026-10-01 | 2026-10-01 | registered | student id |
| `01MAAYBR0A6RV9QHY3BS7TV00X` | Advising outreach enrollment | advising-outreach | 2026-09-01 | 2026-12-31 | on-leave, registered | student id |

### Annual census enrollment

- ID: `01MAAYBR09W7D973DH25R87091`
- Name: Annual census enrollment [S1]
- Definition: For the annual census, a student is enrolled when they hold at least one registration with status registered on the census date. Each student counts once, by student ID. [S1]
- Other name: enrolled [S1]
- Purpose: annual-census [S1]
- Valid from: 2026-10-01 [S1]
- Valid to: 2026-10-01 [S1]
- Applies to: Registration [S1]
- Status column: status [S1]
- Allowed status: registered [S1]
- Counted once by: student id [S1]

### Advising outreach enrollment

- ID: `01MAAYBR0A6RV9QHY3BS7TV00X`
- Name: Advising outreach enrollment [S2]
- Definition: For advising outreach, a student is enrolled when they hold a registration with status registered or on-leave as of the supplied date. Each student counts once, by student ID. [S2]
- Other name: enrolled [S2, S6]
- Purpose: advising-outreach [S2]
- Valid from: 2026-09-01 [S2]
- Valid to: 2026-12-31 [S2]
- Applies to: Registration [S2]
- Status column: status [S2]
- Allowed status: on-leave, registered [S2]
- Counted once by: student id [S2]

## Conflicts and dispositions

- `cg_0d26339c64ee4f41` on Advising outreach enrollment (`01MAAYBR0A6RV9QHY3BS7TV00X`), Allowed status (allowedStatus): The PKC decision is recorded advising policy. The DEKC extract is legacy query behavior and is not policy (R-001).
  - Credited `clm_5541e9a8304be3c7f96dcd75`: on-leave, registered [S2]
  - Excluded `clm_5f5ba7307bca7468fc022472`: registered [S6]

## Relations

### registers for

- ID: `01MAAYBR05VRZAZYPB7TBFZC3E`
- Name: registers for [S3 inferred]
- From: Student [S3 inferred]
- To: Registration [S3 inferred]

## Columns

| ID | Name | Belongs to | Column | Type | At least | At most | More |
|---|---|---|---|---|---|---|---|
| `01MAAYBR060MHTW2FMS1MRDKNB` | student id [S3] | Registration [S3] | registration.student_id [S3] | xsd:string [S3] | 1 [S3] | 1 [S3] |  |
| `01MAAYBR071QVVJ0SXFN7DFFX1` | status [S3] | Registration [S3] | registration.status [S3] | xsd:string [S3] | 1 [S3] | 1 [S3] |  |
| `01MAAYBR08GQ9TN6APMAQVDGH2` | effective date [S3] | Registration [S3] | registration.effective_date [S3] | xsd:date [S3] | 1 [S3] | 1 [S3] |  |

## Examples

### Student S001

- ID: `01MAAYBR0B139VXJ6QHJN3T8ZE`
- Name: Student S001 [S4]
- Example of: Student [S4]
- Related to: registers for Registration R001 [S4]

### Registration R001

- ID: `01MAAYBR0CG9SV4A4T932V473B`
- Name: Registration R001 [S4]
- Example of: Registration [S4]

## Concept view

```mermaid
classDiagram
    class n_01MAAYBR01M1A69Q7NJD6HZAHA["Student"]
    class n_01MAAYBR03NSAYFEXTJVJW04A7["Registration"]
    class n_01MAAYBR09W7D973DH25R87091["Annual census enrollment"]
    class n_01MAAYBR0A6RV9QHY3BS7TV00X["Advising outreach enrollment"]
    n_01MAAYBR01M1A69Q7NJD6HZAHA --> n_01MAAYBR03NSAYFEXTJVJW04A7 : registers for
    n_01MAAYBR09W7D973DH25R87091 ..> n_01MAAYBR03NSAYFEXTJVJW04A7 : applies to
    n_01MAAYBR0A6RV9QHY3BS7TV00X ..> n_01MAAYBR03NSAYFEXTJVJW04A7 : applies to
```

## Object view

```mermaid
flowchart LR
    n_01MAAYBR0B139VXJ6QHJN3T8ZE["Student S001"] -->|"registers for"| n_01MAAYBR0CG9SV4A4T932V473B["Registration R001"]
```

## Lifecycle view

### Registration

```mermaid
stateDiagram-v2
    [*] --> registered
    registered --> on_leave : leave starts
```

## Schema view

```mermaid
erDiagram
    REGISTRATION {
        string student_id
        string status
        date effective_date
    }
```

## Sources

- S1: `pkc:decision/adr-annual-census-enrollment` (PKC), file `pkc/decisions/census.md`, section `census-rule`, revision `e90d3ed85e58`, date not stated
- S2: `pkc:decision/adr-advising-outreach-enrollment` (PKC), file `pkc/decisions/advising.md`, section `outreach-rule`, revision `3b8907d145ca`, date not stated
- S3: `dekc:table/enrollment.registration` (DEKC), file `dekc/tables/registration.md`, section `registration-grain`, revision `8b47c2093f88`, date not stated
- S4: `dekc:table/enrollment.registration` (DEKC), file `dekc/tables/registration.md`, section `registration-rows`, revision `8b47c2093f88`, date not stated
- S5: `dekc:table/enrollment.registration` (DEKC), file `dekc/tables/registration.md`, section `registration-status-lifecycle`, revision `8b47c2093f88`, date not stated
- S6: `dekc:lineage/registration-to-enrollment-roster` (DEKC), file `dekc/lineage/roster.md`, section `roster-path`, revision `66544818b5ea`, date not stated
