# Approvals

A version counts as approved when a record in Git says that the steward accepted it. The record names the exact version by its digest. `resolve` and `export` use only approved versions.

ONKC checks the digest. **It does not check who wrote the record.** Whoever can commit to the project can approve, and the Git history shows the author name in the commit, which anyone can set. If that is not enough for a project, [require Touch ID](#require-touch-id).

## Approve a version

1. Seal the reviewed revision. `seal` prints its digest and approves nothing.
2. The steward reads `review/ontology.md` and the row tables, and decides on that digest.
3. Write the record:

   ```bash
   onkc record --state .onkc --digest <full digest> --status accepted --steward "<name>"
   ```

4. Commit the new file, `onkc/approvals/<digest>.md`, and nothing else with it. The record counts from that commit on.

An agent may do steps 3 and 4, but only after the steward accepted that exact version.

ONKC reads the record from the current commit of the Git repository that holds the state folder, whichever branch that is. To approve through a pull request, commit the record on its branch: the project has the approval when the pull request is merged. If the state folder is outside the project, give `--project <a folder in the project>` to `record`, `resolve`, `export` and `status`.

## The record

```markdown
---
type: Ontology Approval
schema: onkc.approval-record/1
status: accepted
ontology_id: "<ontology ID>"
snapshot_digest: <digest>
tables_digest: <digest>
steward: "<name>"
decided_at: 2027-01-02T18:00:00Z
---
```

- `status` is `accepted`, `returned`, `rejected` or `withdrawn`. Only `accepted` approves.
- `tables_digest` names the row tables, which the snapshot digest does not cover. If one is added or removed, ONKC refuses the version with `tables-changed`.
- `decided_at` is the time in UTC when the record was written. The accepted version with the latest time is the current one.
- The record is not part of the digest, so writing it does not change the version.

## Change or withdraw a decision

Run `onkc record` again with `--status withdrawn` (or `returned`, or `rejected`), and commit. Git keeps the earlier record. Do not delete the file instead: after that commit, no answer can say that the version was withdrawn. The version accepted before it then becomes the current one. To have none, withdraw that one too.

Any change to a claim, a source or the review document makes another version with another digest. It has no record, so it is not approved. The version accepted before stays in use until the new one is accepted.

An ONKC update that changes the text of the review document makes an old version fail with `review-text-mismatch`. Seal it again. If the digest differs, it needs a new record.

## What an answer says

Each answer and export has `approval`:

| `kind` | Meaning |
| --- | --- |
| `record` | An accepted record. `ontology_id`, `steward` and `decided_at` come from the record, and `project` is the folder of its repository. The files of an export leave `project` out. `commit`, `author` and `date` are from the last commit that changed it. `"history": "shallow"` means that the real commit can be older than this clone |
| `signed` | A steward's signature, see [Touch ID approvals](touch-id.md) |
| `test` | The test replay. No steward approved anything |

Without `--digest`, `resolve` and `export` use the newest accepted version. If that version cannot be used, for example because its stored file is damaged, they stop and do not use an older one. If a record that does not count is newer than the version in the answer, or its time is not known, the answer lists it in `approval_problems`.

`status` lists the approval of each version in `approvals`, and the reasons why others do not count in `approval_problems`.

## Require Touch ID

With Touch ID required, a record approves nothing, and the steward signs with a key on their Mac. [Touch ID approvals](touch-id.md) has the setup. Each of these turns it on alone. Only the steward list is protected from an agent. If the last one is removed, records count again:

- **The steward list, `/etc/onkc/stewards.json`.** While a computer has one, every ontology needs a signature there. Only an administrator can change that file, so an agent cannot turn the requirement off. To let records count for one ontology on that computer, an administrator adds its exact ID: `"record_is_enough": ["<ontology ID>"]`. A misspelled ID has no effect, so a signature is still needed.
- **A policy file in the project.** Commit `onkc/approval-policy.json` with `{"schema": "onkc.approval-policy/1", "requires": "touch-id"}`. Each computer then needs the signature, also one without a steward list. This file is a safeguard against a lost list, not against an agent: whoever can commit can remove it. It overrides `record_is_enough`. ONKC looks for it in each repository above the state folder, and in the one that `--project` names.
- **A signed decision in the state folder.** That folder then counts only signatures. Whoever can write there can empty the log, or use a new state folder.

On a computer without the list, somebody can also copy or move the state folder out of the project, also with a link in its place, and use a record in another repository. The `project` in each answer shows which one it was.

If the list is missing or cannot be used, ONKC says so and approves nothing. A folder `/etc/onkc` without the list counts as a lost list. ONKC cannot notice that a computer should have a list if the whole folder is gone, the project has no policy file, and the state folder has no signed decision. Commit the policy file in each project that needs Touch ID.

The list does not name projects by their repository, because an agent can change the address of a repository. It can still name an ontology by another ID. That is then another ontology, and it needs a signature too, unless the administrator exempted that ID.

## Check an export from someone else

`onkc verify-export --export <folder>` checks that the record in the export is for the sealed content, and that `ontology.md` and the three Turtle files are what ONKC writes for it. It does not check the row tables, or the commit and author that the export names. It cannot tell who wrote the record: look at the Git history of the project for that. For a signed export, add `--public-key <file>`. An export with a record never passes with `--public-key`.

An export holds the sealed content, with each claim and the path of each source, and the name of the person who committed the record. Share it only with people who may see those.

## Reasons that a record does not count

| Reason | Meaning |
| --- | --- |
| `no-approval-record`, `no-record-for-this-version` | There is no record, or none for the digest that you asked for. `expected` has its path |
| `record-not-committed` | The record is not in the current commit, or the file in the folder is changed, missing or a link |
| `status-returned`, `status-rejected`, `status-withdrawn` | The steward did not accept the version, or took the acceptance back |
| `unknown-status` | The status is not one of the four words, in lower case |
| `malformed-record`, `record-not-readable` | A field is missing or wrong, or the file or its folder cannot be read |
| `record-for-another-version`, `record-for-another-ontology` | The file name, the digest or the ontology ID do not fit together |
| `decided-in-the-future` | The time in the record has not come |
| `not-sealed-here` | The newest accepted version is not in this state folder. Seal it again from the same evidence, or ask for an older one by its digest |
| `accepted-at-the-same-time`, `several-ontologies` | It is not clear which version is the current one. Ask for one by its digest |
| `tables-changed`, `review-text-mismatch`, `snapshot-blocked`, `rows-not-bound`, `stored-snapshot-fails-its-digest`, `stored-snapshot-not-readable` | The stored version is not the accepted one, or its file is damaged. Seal it again into a new state folder |
| `project-not-found` | `--project` names a folder that does not exist |
| `state-not-in-a-project`, `git-missing` | The state folder is not in a Git repository that works, or git is not installed |
| `touch-id-required` | A signature is needed. `because` says why. With a `record`, that record has no effect: it cannot take back a signed approval either. [Withdraw it in the steward list](touch-id.md#the-steward-list) |
| `bad-approval-policy` | The policy file is damaged, or missing from the folder. It still requires Touch ID |
| `withdrawn` | The steward list withdraws this version |
| `not-signed` | A line in the decision log. Only signed lines count, and never in place of a record |
| Another reason | See [Touch ID approvals](touch-id.md) |

## Errors of `onkc record`

With each of these, no record was written: `no-state-folder`, `unknown-snapshot` and `invalid-digest` (nothing with this full digest is sealed there), `snapshot-blocked` (a conflict is open), `review-text-mismatch`, `test-state` (a test folder cannot get a real approval), `bad-steward-name`, `record-path-not-usable` (a link or another kind of file is in the way), and the reasons above.

## Move from an earlier version

- **From 0.2.0 without real approvals:** if `/etc/onkc` exists, an administrator removes it or exempts the ontology. Otherwise there is nothing to remove. Seal the version and write its record.
- **From 0.2.0 with signed approvals:** they still count, and that state folder still needs signatures. To change to records, an administrator removes `/etc/onkc` or adds the ontology to `record_is_enough`. Then seal into a new state folder and write a record for each version that should count.
- **From 0.1.x:** approvals from the decision log do not count, as in 0.2.0. Seal into a new state folder, and have the steward accept that version.
- **Test folders** stay as they are. A record does not count there.
