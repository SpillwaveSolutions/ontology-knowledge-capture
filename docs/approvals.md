# Signed approvals

An approval counts when a steward signed it with a hardware key. ONKC checks the signature again each time it reads a version. This page describes the format. The command that asks for the signature, `onkc approve`, does not exist yet, so there is still no complete route for a real approval.

## What is signed

One decision covers one repository, pull request, commit and digest:

```json
{"envelope": "onkc.signed-decision/1",
 "statement": {"schema": "onkc.decision-statement/1", "repository": "owner/name", "pr": 7, "head": "<commit>",
               "snapshot_digest": "<digest>", "tables_digest": "<digest>", "decision": "approved", "steward": "<id>", "decided_at": "2026-12-01T10:00:00Z"},
 "signature": "-----BEGIN SSH SIGNATURE-----..."}
```

`tables_digest` names the row tables, which the snapshot digest does not cover: it is the SHA-256 of the RFC 8785 JSON of each table's name and source pin. If a table is removed or added, the version is refused with `tables-changed`.

`decision` is `approved`, `returned` or `rejected`. The signature is made with `ssh-keygen -Y sign -n onkc-approval-v1` over the RFC 8785 JSON of the statement. The decision ID is the SHA-256 of the same bytes.

For one digest the latest decision counts, and a no wins over a yes with the same time. A no to a newer version leaves the older approved one in use.

At each read, ONKC also works out the open conflicts from the sealed claims, and writes the review document again to compare it with the one that was approved. An ONKC update that changes the text of the review document therefore needs a new approval.

## The steward list

`/etc/onkc/stewards.json` holds the people who can approve. The file and each folder above it must belong to root, and nobody else may have write permission. No option or environment variable points to another file.

```json
{"schema": "onkc.stewards/1",
 "stewards": {"<id>": {"public_keys": ["sk-ecdsa-sha2-nistp256@openssh.com AAAA..."], "repositories": ["owner/name"]}},
 "withdrawn": ["<decision ID, or the digest of a version>"]}
```

- The file and its own folder must not be links, and on macOS nothing on the path may have an access control list.
- Only keys of the type `sk-ecdsa-sha2-nistp256@openssh.com` are accepted. A Touch ID key has this type. ONKC cannot check that the private half of a key is really in hardware, because a program can make a key of this type too. Make the key yourself, and put only that one on the list. ONKC also needs the touch flag in each signature, because `ssh-keygen -Y verify` accepts a signature without one.
- To withdraw a version, add its digest to `withdrawn`. This ends each approval of it, also one that comes later. A decision ID ends only that one decision, so another approval of the same version still counts.
- To stop trusting a key, remove it. Each decision made with it stops counting, also a rejection. If that steward rejected a version that another one approved, add the digest of the version to `withdrawn`.
- A list with a mistake, an unknown field or a repeated name is not used at all, and nothing is approved.

## Tests

The test replay (`onkc review`) works only in a state folder made with `seal --test-state`. Each answer and export from such a folder has `"approval": {"kind": "test"}`, and the exported `ontology.ttl` has the status `test-approved` in place of `approved`. `declarations.ttl` and `shapes.ttl` say nothing about an approval.

## Check an export from someone else

`onkc verify-export --export <folder> --public-key <file>` checks the signature, the sealed content, `ontology.md`, the three Turtle files and the approval in `receipts/export.json`. It also finds files that ONKC did not write, except `.DS_Store`. It does not check the rest of `receipts/export.json`, such as its member lists, or the reports on each file (`receipts/*.ttl.json`). Get the public key from the steward, not from the export. Use the ONKC version that made the export: another version can write the same content differently, which shows as `changed-file` or `review-text-mismatch`.

The sealed content (`receipts/sealed.json`) holds each claim and the path of each source, so share an export only with people who may see those. It does not hold the rows of a table.

## What this does not protect against

- **A person who touches the sensor for the wrong prompt.** Touch it only for an approval that you expect.
- **Changed software.** A program that runs as you can change ONKC itself on that computer, and a program that runs as root can change the steward list. Another person can check an export with their own copy.
- **Lines removed from the log.** A program that can write the state folder can remove a later rejection or the newest approval, and the older approval then counts again. To end an approval for good, use `withdrawn`.
- **A different project in the folder.** Each answer names the repository of its approval: check it. If the approvals in one folder are for more than one repository, ask for a version by its digest. There is no current one.
- **A folder marked as a test.** A program can add `TEST-STATE` to a folder. Its real approvals then stop counting, and its answers say `test`.
- **A late withdrawal.** A person who holds an earlier export does not see it, or that a key was removed from the list.

## Reasons that a line does not count

`status` lists them as `approval_problems`, and `resolve` does so when nothing is approved.

| Reason | Meaning |
| --- | --- |
| `no-steward-list`, `steward-list-not-protected`, `steward-list-unreadable`, `bad-steward-list`, `unsupported-system` | The steward list cannot be used, so nothing counts |
| `not-signed`, `malformed-decision`, `unreadable-line` | The line is not a signed decision |
| `not-a-steward`, `not-a-steward-here` | The list does not name this person, or not for this repository |
| `bad-signature`, `no-touch` | The signature does not fit the statement and the keys, or was made without a touch |
| `several-repositories` | The approvals are for more than one repository, so no version is the current one |
| `withdrawn`, `decided-in-the-future` | The approval was withdrawn, or its time has not come |
| `cannot-check-signature` | `/usr/bin/ssh-keygen` is missing or did not answer, or the steward has too many keys. Nothing counts until it works |
