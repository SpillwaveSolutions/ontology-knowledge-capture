# Signed approvals

An approval counts when a steward signed it with a hardware key. ONKC checks the signature again each time it reads a version. This page describes the format. The command that asks for the signature, `onkc approve`, does not exist yet, so there is still no complete route for a real approval.

## What is signed

One decision covers one repository, pull request, commit and digest:

```json
{"envelope": "onkc.signed-decision/1",
 "statement": {"schema": "onkc.decision-statement/1", "repository": "owner/name", "pr": 7, "head": "<commit>",
               "snapshot_digest": "<digest>", "decision": "approved", "steward": "<id>", "decided_at": "2026-12-01T10:00:00Z"},
 "signature": "-----BEGIN SSH SIGNATURE-----..."}
```

`decision` is `approved`, `returned` or `rejected`. The signature is made with `ssh-keygen -Y sign -n onkc-approval-v1` over the RFC 8785 JSON of the statement. The decision ID is the SHA-256 of the same bytes.

For one digest the latest decision counts, and a no wins over a yes with the same time. A no to a newer version leaves the older approved one in use.

## The steward list

`/etc/onkc/stewards.json` holds the people who can approve. The file and each folder above it must belong to root, and nobody else may have write permission. No option or environment variable points to another file.

```json
{"schema": "onkc.stewards/1",
 "stewards": {"<id>": {"public_keys": ["sk-ecdsa-sha2-nistp256@openssh.com AAAA..."], "repositories": ["owner/name"]}},
 "withdrawn": ["<decision ID>"]}
```

- Only hardware-backed keys (`sk-ecdsa-sha2-nistp256@openssh.com`, `sk-ssh-ed25519@openssh.com`) are accepted. ONKC also needs the touch flag in each signature, because `ssh-keygen -Y verify` accepts a signature without one.
- To withdraw an approval, add its decision ID to `withdrawn`. It stays withdrawn when someone adds its line to the log again. A signed `rejected` decision also ends an approval, but a person who can write the log can remove that line.
- To stop trusting a key, remove it. Each approval made with it stops counting.
- A list with a mistake, an unknown field or a repeated name is not used at all, and nothing is approved.

## Tests

The test replay (`onkc review`) works only in a state folder made with `seal --test-state`. Each answer and export from such a folder has `"approval": {"kind": "test"}`.

## Check an export from someone else

`onkc verify-export --export <folder> --public-key <file>` checks the signature, the sealed content, `ontology.md` and the three Turtle files. Get the public key from the steward, not from the export. Use the ONKC version that made the export: another version can write the same content differently, which shows as `changed-file` or `review-text-mismatch`.

The sealed content (`receipts/sealed.json`) holds each claim and the path of each source, so share an export only with people who may see those. It does not hold the rows of a table.

## What this does not protect against

- **A person who touches the sensor for the wrong prompt.** Touch it only for an approval that you expect.
- **Changed software.** A program that runs as you can change ONKC itself on that computer, and a program that runs as root can change the steward list. Another person can check an export with their own copy.
- **A late withdrawal.** A person who holds an earlier export does not see it.

## Reasons that a line does not count

`status` lists them as `approval_problems`, and `resolve` does so when nothing is approved.

| Reason | Meaning |
| --- | --- |
| `no-steward-list`, `steward-list-not-protected`, `steward-list-unreadable`, `bad-steward-list`, `unsupported-system` | The steward list cannot be used, so nothing counts |
| `not-signed`, `malformed-decision`, `unreadable-line` | The line is not a signed decision |
| `not-a-steward`, `not-a-steward-here` | The list does not name this person, or not for this repository |
| `bad-signature`, `no-touch` | The signature does not fit the statement and the keys, or was made without a touch |
| `withdrawn`, `decided-in-the-future` | The approval was withdrawn, or its time has not come |
| `cannot-check-signature` | `/usr/bin/ssh-keygen` is missing or did not answer |
