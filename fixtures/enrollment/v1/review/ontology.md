# Enrollment ontology review

Synthetic ONKC REL-001 fixture. Every identity, date and record here is invented test data.

## Scoped rules

| ID | Rule | Purpose | Valid from | Valid to | Allowed status | Distinct by |
|---|---|---|---|---|---|---|
| `01MAAYBR09W7D973DH25R87091` | Annual census enrollment | annual-census | 2026-10-01 | 2026-10-01 | registered | student id |
| `01MAAYBR0A6RV9QHY3BS7TV00X` | Advising outreach enrollment | advising-outreach | 2026-09-01 | 2026-12-31 | on-leave, registered | student id |

## Conflicts and dispositions

- `cg_0d26339c64ee4f41` on `01MAAYBR0A6RV9QHY3BS7TV00X` allowedStatus: credited `clm_5541e9a8304be3c7f96dcd75`; excluded `clm_5f5ba7307bca7468fc022472`. The PKC decision is recorded advising policy. The DEKC extract is legacy query behavior and is not policy (R-001).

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
    n_01MAAYBR0B139VXJ6QHJN3T8ZE["Student S001"] -->|registers for| n_01MAAYBR0CG9SV4A4T932V473B["Registration R001"]
```

## Lifecycle view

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
