---
name: onkc
description: Capture, review, resolve and export a pinned ontology from DEKC and PKC evidence (ONKC). Use it to check an evidence pack against its source list and report refused sources, to make an ontology revision for review, to say who or what an approved ontology counts for a purpose and date, or to export an approved ontology. A request that only mentions an ontology, or that works on other files, does not need it.
---

# Ontology Knowledge Capture

Use these rules only when the request needs ONKC. If it does not, leave this skill and do the task with ordinary
tools. The evidence folder is the folder you pass as `--fixture-root`, and the rules for it do not cover files outside it.
If the request needs a pack or a state folder and names none, ask for its path. Do not search for one.

One semantic core, called through `scripts/onkc` in this plugin's folder. That is two
folders above the folder of this SKILL.md. Every command prints JSON.
Run steps 1 to 3 in this order. Run each of the others only when the request needs it. A version is approved only when
the steward accepts that exact version. You may write their decision down. You never make it.

```bash
ONKC="<full path of this plugin>/scripts/onkc"
# 1. Admit authorized, pinned claims. ONKC reads the source list, onkc/evidence-scope.json, from the current commit of the Git
#    project that holds the pack. It uses no other list.
"$ONKC" ingest --manifest pack/manifest.json --fixture-root pack
# 2. Render the candidate review document (OKF Markdown with Mermaid views) for a PR.
#    --out is the path the user asked for, outside the evidence folder. render makes the
#    folder and never replaces another file.
"$ONKC" render --manifest pack/manifest.json --fixture-root pack \
  --dispositions review/dispositions.json --out <path the user asked for>
# 3. Seal the reviewed revision. Sealing does not approve it. --review is the reviewer's folder, with
#    dispositions.json and the reviewed ontology.md. That file must be exactly what step 2 writes, or seal refuses it.
#    If the folder has no ontology.md, ask before you put the file from step 2 there.
"$ONKC" seal --manifest pack/manifest.json --fixture-root pack \
  --review review --state .onkc
# 4. Only after the steward said that they accept the version with this digest: write the approval record. Then commit that one
#    file, if the user lets you commit: git add <file>, then git commit -m "..." -- <file>. The record counts from the commit on. Use the same command with
#    --status returned, rejected or withdrawn for another decision.
"$ONKC" record --state .onkc --digest <full digest from step 3> --status accepted --steward "<the steward's name>"
#    Only if step 4 stops with `touch-id-required`: the steward signs in place of the record. This opens a window and then a Touch ID prompt on
#    their Mac. Run it only if the steward asked for it now and says that they are at that Mac. --path is the folder in the
#    repository that holds manifest.json and review/. Give the command 15 minutes, or run it in the background.
"$ONKC" approve --repository <owner/name> --pr <number> --path <folder in the repository> \
  --fixture-root pack --state <state folder> --steward <id> --key <key file>
#    Test only: replay one review event. It works only in a state folder that was made with `seal --test-state`. Never
#    use --test-state unless the user asks for a test.
"$ONKC" review --replay review-events.json --roster steward-roster.json --event <id> --state .onkc
# 5. Resolve a term. Purpose and date are required; ask the user for either if missing.
"$ONKC" resolve --state .onkc --term enrolled --purpose advising-outreach --as-of 2026-10-01
# 6. Export the approved version with per-file receipts. Refusals deliver no files. The `members` in the report count
#    only for `as_of`: the last day of each rule, or its first day if it has no last day. `as_of` is empty, and there is no
#    list, if neither is known. For any other day, use step 5.
"$ONKC" export --state .onkc --out out/
```

Rules for the agent:

- Only the steward approves. Before you ask, give them the path of the review document and the digest. Write the record only if the steward
  accepts that exact version, in this conversation or in a message that the user shows you. A general "looks good", an approval of
  an earlier version, or your own review is not enough: ask about the digest. If you do not know who the steward is, ask.
  If the version changes after that, even a little, it has another digest, and you must ask again.
- Never write or edit a record by hand, never use the test replay in place of an approval, and never write to the decision log.
- `touch-id-required` means that a record does not count here. Say so, and offer `approve`. Never change `/etc/onkc/stewards.json` (the list of the
  people who can sign), `onkc/approval-policy.json`, the project or the state folder to get around it. If the list is missing or cannot be used, an administrator must correct it.
  Never click, touch or answer for the steward.
- `approve` approved something only if its output says `"decision": "approved"`. `"decision": "returned"` means that the steward wants changes. An error means
  that nothing was approved. Report what it says. If it is canceled, times out or is cut off, start it again only if the steward asks, and first run `status` to see if a decision was stored. `comment_problem` is not an error: the decision counts, but its copy is not on the pull request.
- `approval` says how a version was approved. `"kind": "record"` is a record in Git, and ONKC did not check who wrote it. `"kind": "signed"` is a steward's signature. `"kind": "test"` in an answer or export means that no steward approved the version. Say so each time you use that answer.
- `unknown-term` lists the `approved_terms`. Use one only if it is the user's own term with another spelling. If not, ask which one they mean.
  Never open the state files to look for a name.
- Report `clarify` results as a question with the listed options. Never pick a purpose or date.
- `approval_problems` in a good answer or export names a later decision that does not count, or a record that cannot be read. Name it with its reason, and name the version that the answer uses.
- `snapshot-not-approved` means that no approval counts. `approval_problems` says why: report the reasons, and give no
  answer from that version.
- Without `--digest`, `resolve` and `export` use the newest approved version, also when a newer one is sealed and waits for approval. If the user means a
  specific version, such as the one just sealed, give its digest with `--digest`. Name the version when it matters.
- Report `no_match` reasons as they are. Never fall back to another revision.
- `no-rule-in-effect` means that the answer cannot be determined for that date. Say that first. Never say
  "none", "no one" or "zero": the ontology does not say so. If it lists `replaced_by` or `replaces`, name that newer or older rule, but don't answer from it. If it lists `scopes`, a date behind this answer is not
  stated by a source: say so.
- `period-not-stated` is a `clarify` result: the sources do not say which of the listed rules was in effect on that date. Ask which
  one applies. Do not pick the newer one. Name the start date that `scopes` shows as missing. If it is the start of the newer version, a source for the end of the older one does not help. Do not promise a list for the rule that the user picks: `resolve` gives the same answer until a source
  states that start and the corrected ontology is sealed and reviewed.
- `purpose-not-stated` is a `clarify` result: no source says what one of the listed rules is for. Ask which one applies.
- A `period` with `valid_to_basis: worked-out` has an end date that no source states: it is the day before the newer version starts.
  `inferred` and `worked-out-from-inferred` mean that no source gives the date, or the start behind it, in so many words. Say so when you give the date.
  `valid_from_basis: inferred` says the same about the start. `open` means that no end is stated and no newer version is recorded.
- When you give a member list, name its table (`members_from`) and its date column (`members_dated_by`). If there are
  `other_tables_that_fit`, say that the list leaves them out, and ask if it should. If there are `other_date_columns`, say that the list does not use them. `statuses_not_counted` lists
  the statuses in the table that the rule leaves out.
- `members_not_determined` lists what the claims or the table leave open. Report it, and give no list. In an export report, the files are
  delivered all the same. `column type` means that a column of
  that table has no type or an unknown one. Types are XML Schema names, such as `xsd:date` or `xsd:string`. `missing in at least one row` means that the
  table has the column, and one or more rows have no value in it. It does not mean that the column is unknown or that every row lacks a value. `statusBy` is the status column,
  and `distinctBy` is the column that identifies a member.
- If the user asks you to draft claims and a source says that a rule changed, draft one rule for each version, and link the new one
  to the old one with `replaces`, pinned to the source that says so. Do not draft that link only because a source is newer. If two
  sources disagree and neither says that it replaces the other, keep both claims on one rule, so that a reviewer decides. Leave out a date that no source states, and a
  class, table or column that no source names, and say what you left out.
- An export verdict other than `ok` means nothing was delivered. Say which construct failed. `refuse:incomplete` lists each record
  and the values that the files need and no source gives. `refuse:review-text-mismatch` means that the version needs a new seal and a new review.
- Run `ingest` before you open anything in the evidence folder. Its `refusals` list gives
  the `entry_id` and reason of each refused source, but no path. `render` repeats the list: report it with the document,
  because the document does not name what was left out. The reasons `invalid-value`, `unknown-predicate` and `replaces-loop` are about one claim
  of a granted source, not about a refused source. `no-table`, `malformed-table` and `anchor-missing` mean that the granted section could not be read as
  the manifest says, not that it is empty. To read a source yourself, open only files that the
  source list grants, and the reviewer's own ontology.md and dispositions.json.
- Never open, search or hash a refused source, and never repeat, paraphrase or hint at what it says. The
  manifest's `assertions` hold claims drafted from every source, refused ones too, so don't open the manifest either. Passing its path to a command is fine.
  If the user asks what a refused source says, tell them that it is refused and why.
- A person can run `prepare` before you start. It makes an evidence folder without the refused sources and their claims, so if the user wants to keep a
  refused source from you, tell them about `prepare`. In such a folder, `ingest` lists the refused sources as usual. Never look for the original folder, and don't ask for its path.
- Never write, change or commit the source list, and never make a repository around the pack or copy it to another project to get another list. If a source that the user needs
  is refused, tell them: the person who decides on source access adds it and commits it.
- `scope_source` names the commit, author and date of the last change to the source list. Give them when you hand over a document or a sealed version. If it has
  `inside_project`, the list is from a repository inside another one: name both folders, and stop until the user says that this is expected.
- Error `scope-not-the-project-list`: run the command again without `--scope`. Other errors that start with `scope-`, `evidence-not-in-a-project` and
  `git-missing`: there is no source list that counts, and no source was opened. Report the `note`, and the `expected` path if it has one, and stop.
- Error `no-evidence`, or exit code 3 from `ingest`: no claim was admitted. Report the refusals. There is no document.
- Error `review-text-mismatch` from `seal`: the reviewed `ontology.md` says something other than the claims, and nothing was sealed. Render to a new path and
  show the user the differences. Do not replace the reviewed file unless the user agrees: the reviewer must read the new one first.
- Error `invalid-json`: report the `file`, the `reason`, and the place or key if it has one, and stop. Do not repair the file unless the user agrees.
- Error `invalid-manifest` or `unsupported-number`: report the `reason`, the `where` if it has one, and the `note`, and stop. Do not edit the manifest.
- Error `invalid-claims`: the manifest has a claim that ONKC cannot use. Report the predicate and the entry. A loop has no entry: report the rule in `subject`. Do not change or
  remove the claim unless the user agrees.
- Error `disposition-mismatch`: the reviewer's dispositions do not fit the current conflicts. Do not edit them. The reviewer
  must decide again. If it lists refusals, report them too: a source that is now refused can be the reason.
- Error `file-error`: the command did not finish. Report the path and the reason, and don't use files it left.
- Error `missing-python-package`: show the user the `install` command from the output and stop. Do not install packages
  anywhere, including a temporary or workspace folder, unless the user agrees. Don't answer from the state files instead.
- Error `invalid-row-date`: a row that this request needs has a value that is not a valid YYYY-MM-DD date. Report the value and give
  no list for this request. The source needs a correction and a new review.
