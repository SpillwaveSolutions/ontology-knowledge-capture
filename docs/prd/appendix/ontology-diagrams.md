# Enrollment ontology: visual output examples

## TL;DR

- ONKC generates meaningful Mermaid views as part of each ontology Markdown package, not just for the PRD.
- All diagram nodes refer to stable ontology IDs or documented example/mapping IDs. Captions explain what is omitted, inferred or only illustrative.

## Concept relationships

```mermaid
classDiagram
    class Student
    class Registration
    class Course
    class Term
    class StatusEvent
    class ReportPurpose
    class EnrollmentRule
    Student "1" --> "0..*" Registration : has
    Registration "*" --> "1" Course : for
    Registration "*" --> "1" Term : during
    Student "1" --> "0..*" StatusEvent : has
    EnrollmentRule "*" --> "1" ReportPurpose : scoped to
    EnrollmentRule --> StatusEvent : evaluated at date
```

## Object view: a concrete case

```mermaid
flowchart LR
    S17["Student 17"] -->|registered on| C["Fall census date"]
    S17 -->|later takes| L["Leave of absence"]
    C -->|included in| R1["Census roster"]
    L -->|eligible for| R2["Advising outreach today"]
```

## State view: one illustrative student lifecycle

```mermaid
stateDiagram-v2
    [*] --> Admitted
    Admitted --> Registered: enrollment confirmed
    Registered --> OnLeave: leave starts
    OnLeave --> Registered: student returns
    Registered --> Completed: program completed
```

## Schema view: how meaning binds to data

```mermaid
erDiagram
    STUDENT ||--o{ REGISTRATION : has
    TERM ||--o{ REGISTRATION : schedules
    STUDENT ||--o{ STUDENT_STATUS_EVENT : records
    STUDENT {
        int student_id PK
    }
    TERM {
        int term_id PK
        date census_date
    }
    STUDENT_STATUS_EVENT {
        int student_id FK
        date valid_from
        string status
    }
```

The schema shows where evidence lives; it does not determine which rule applies. For the census count, one student on the roster counts once even with multiple registrations. For advising, the effective date is today, and students on leave are included by design.

## Diagram selection and validation

Generate a concept map when relationships matter, an object view for a concrete instance, a state diagram for modeled state changes, and a schema/ER diagram when the ontology maps to a data model. Add other views only when they answer a reader's question. Use the same ontology IDs or explicit mapping IDs, deterministic labels, and a text explanation. Validate Mermaid syntax and that relation directions, lifecycles and schema references match the selected revision. Do not fabricate missing relationships or put protected data in examples. For the pilot, all four views apply; for other domains, record a reason when a view would add no information.
