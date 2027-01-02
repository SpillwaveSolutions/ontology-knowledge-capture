# How the code is layered

| Folder | What it does | May import |
|---|---|---|
| `src/core` | Reads evidence, makes records, seals, stores and resolves versions | `core`. Only `core/store.py` may also import `views.render` |
| `src/views` | Writes the review document from records | `views`, and the parts of `core` that work on records: `canon`, `ingest`, `period`, `snapshot` |
| `src/exports` | Writes and checks the Turtle files | `exports`, `views`, `core` |
| `src/approval` | Asks a steward for a signed approval, for projects that require Touch ID | `approval`, `core` |
| `src/onkc.py` | The command line | All of them |

**Why the store imports the renderer.** A person approves the review document, and the digest covers only its hash. The store therefore writes the document again from the sealed claims and compares the two, when a version is sealed, accepted in a record, approved with a signature, and read. The test replay does not compare them. No part of `core` that the renderer uses imports the store, so there is no circle.

`tests/core/test_layers.py` checks this table.
