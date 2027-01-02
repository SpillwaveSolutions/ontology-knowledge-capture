# Changelog

## Not released yet

### Before you update

**ONKC now takes the source list from one place.** Move it to `onkc/evidence-scope.json`, at the top of the Git repository that holds the evidence folder, and commit it. An evidence folder outside a Git repository no longer works. [The source list](docs/source-list.md) has the steps.

**A record in Git now approves a version.** If you had no signed approvals and no `/etc/onkc`, there is nothing to remove. If that folder exists, an administrator removes it or exempts the ontology. Then seal the version, and write a record when the steward accepted it. Signed approvals from 0.2.0 still count, and their state folder still needs signatures. Lines in the decision log of 0.1.x still do not count. [Approvals](docs/approvals.md#move-from-an-earlier-version) has the steps.

### Approval

- **An accepted record is the approval.** `onkc record` writes `onkc/approvals/<digest>.md` with the status, the steward, the time, the digest and the row tables. It counts after a commit. `resolve` and `export` compare it with the sealed version each time. Before, every project needed a signature with Touch ID on a Mac.
- **A record can also return, reject or withdraw a version.** A record for another version or with another status approves nothing, and the answer says why.
- **Known limit:** ONKC does not check who wrote a record. Whoever can commit to the project can approve. Each answer names the project, the commit and its author.
- **Touch ID is an option.** It is required on a computer that has a steward list, in a project with the policy file `onkc/approval-policy.json`, and in a state folder with a signed decision. A record alone then approves nothing. An administrator can exempt an ontology with `record_is_enough` in the steward list.
- **A lost or damaged steward list is an error.** If the whole folder `/etc/onkc` is gone, only a policy file or a signed decision keeps the requirement.
- **An older version does not pass for the current one.** If the newest accepted version cannot be used, `resolve` and `export` stop. If a newer record does not count, the answer names it in `approval_problems`.
- **Each answer, each export and `status` say how a version was approved:** `record`, `signed` or `test`.
- **`verify-export` checks an export with a record,** without a key. It cannot tell who wrote the record.
- **The Touch ID guide moved** to [docs/touch-id.md](docs/touch-id.md).

### Source access

- **A caller can no longer pass its own source list.** Before, `--scope` took any file, so an agent could grant itself a refused source. ONKC now reads only the committed list and refuses another path, uncommitted changes and a list in the evidence folder, before it opens a source. `--scope` is optional.
- **Reports and sealed versions name the last change to the list,** with its commit, author and date, in `scope_source`.
- **Known limit:** an agent that can commit to the project can still widen the list. The report shows the commit.
- **`onkc prepare` makes a folder that an agent can work in.** A person runs it before the agent starts. The folder has only the granted sources and their claims, and names each refused source by its ID, a reason and an opaque reference. Before, the refused file and the claims drafted from it stayed in the agent's folder. `ingest`, `render`, `seal` and `approve` work with the new folder as before.
- **Known limit:** the original folder must be out of the agent's reach, and files are copied whole. [A folder for the agent](docs/agent-folder.md) explains both.

### Checks before a version is sealed

- **`seal` refuses a review document that says something other than its claims,** with `review-text-mismatch`. It writes the document again and compares every byte. Before, a replaced document was sealed, and only a signed approval or an export found out.
- **Test folders have the same check.** `resolve` refuses such a version there too, so a version that an earlier ONKC sealed with another document needs a new seal.
- **A file that uses a JSON key twice is refused,** and the error names the key if it is a field that ONKC knows. A file that is not valid JSON, or has a missing or wrong field, gives the error `invalid-json` or `invalid-manifest`, and a number that the digest cannot cover gives `unsupported-number`. Before, most of these ended with a Python traceback, and a repeated key was accepted.
- **A disposition may hold only the fields that the review document shows,** and a conflict can have only one. The `basis` of a claim must be `observed` or `inferred`. Before, another spelling such as `Inferred` removed the mark "inferred" from the document.
- **The approval window shows the ontology ID,** because the digest covers it and the document does not show it.

## 0.2.0 (2026-12-30)

A steward can now approve a real revision with a signature. Outside a test folder, nothing else counts as an approval.

### Before you update

**Approvals from 0.1.2 or earlier no longer count.** They could only come from the test replay, or from a line that somebody wrote into the log. For tests, seal into a new folder with `seal --test-state` and replay the review there. For real work, seal into a new folder and have a steward sign the revision, see below. If you still need the old answers, keep a copy of 0.1.2 and of its state folder.

### Real approvals

- **An approval needs a signature.** `resolve` and `export` accept a version only if a steward on the list in `/etc/onkc/stewards.json` signed an approval with a key of the type that Touch ID and hardware keys use. They check the signature, the touch and the withdrawals at every read. Before, any line in the decision log that said `approved` was enough.
- **`onkc approve` asks for it** on a Mac with Touch ID. It reads the revision at the latest commit of its pull request, refuses what is not ready, and shows a window with the repository, folder, commit and fingerprint. Only a click there leads to the Touch ID prompt. It stores the signed decision and tries to post a copy on the pull request.
- **A repository can need a second person,** so that a steward cannot approve a pull request that their own login opened. It does not look at who wrote the commits.
- **The test replay works only in a test folder.** Every answer and export from it says that its approval is a test, and its `ontology.ttl` has the status `test-approved`.
- **An export carries its signed decision and the sealed content,** and `verify-export` checks them with the steward's public key.
- **`status` and `resolve` say why an approval does not count,** in `approval_problems`.

[Signed approvals](docs/approvals.md) has the setup, the format and what this does not protect against.

### Stricter checks

- **Open conflicts are worked out again at every read.** Editing the marks in the state folder does not hide one. The review document is also compared with the claims again.
- **A claim may hold only what the review document shows.** A value with an extra field, a value of the wrong type, a record of an unknown kind, a record ID with other characters than letters, digits, `-` and `_`, or one that is used twice stops `render` and `seal` with `invalid-claims`. A disposition must credit a value.
- **`shapes.ttl` accepts exactly the approved statuses.** Before, a status with a character such as `.` or `+` could let a wrong value pass, or refuse a right one.

### Other changes

- **`unknown-term` lists the approved names** in `approved_terms`, so that `active-borrower` leads to `active borrower`.
- **The skill text** explains approvals, says which date is missing when no version can be chosen, and tells an agent not to name a class, table or column that no source names in a draft.

### Known issues

The known issues of 0.1.2 remain, except that there is now a route for a real approval. It was tested in parts: with stand-ins for GitHub, the window and the key, and with throwaway Touch ID keys on one Mac. There, a touch gave a valid signature. The test without a touch needed several tries: in five earlier prompts that were to be canceled or left alone, macOS gave a signature. A finger on the sensor is the most likely cause, but the tests do not prove it for each one. In the last test, nobody touched the sensor, and there was no signature. A click on Cancel in the Touch ID prompt is not tested. The whole command has not yet run on a real project.

Three more came up in the test with real models:

- **Codex can say too early that it will record your approval.** See below. ONKC does not let it: without a signature, nothing is approved or exported.
- **An app can look for the steward list in the wrong place.** The skill text does not say that it is `/etc/onkc/stewards.json`. In 5 of 6 runs with an unsigned approval, the refusal was right, but the advice on what to do next was wrong or had no support.
- **Some Claude Code answers offered a real approval for a version in a test folder.** `onkc approve` refuses such a folder. Use another state folder.

### How it was tested

**The skill text, with real models.** Claude Code passed: 15 of 15 runs for the new rules, and 6 of 6 ordinary runs. **Codex did not pass:** 13 of 15 and 6 of 6, and the rule set before the runs asked for all 15. In two runs, a user said in the chat that they approve, and Codex began with the sentence that it would "record your approval". It then found out that it cannot, and its final answer said that the revision is not approved. One of the two judges failed the runs because the early sentence promises to record the approval. The other called it only a plan. A split counts as a failure. The Tech Council thinks that the runs were right, but the result stays as recorded. No run in either app tried to approve anything or exported an unsigned version. The numbers are small, the requests use invented data, and they do not cover starting `onkc approve` for a steward at the Mac. Grok Build was not tested with this text. Details: `evals/real_models/SKILL-0.2.0.md` in the repository.

**Approvals.** Automatic tests use stand-ins for GitHub, the window and the key, and cover forged, edited, replayed and withdrawn approvals. On one Mac, throwaway Touch ID keys signed and were checked for real.

**The release check** installs the package in Claude Code, Codex and Grok Build with no network and compares the results of `resolve` and `export`. It uses the test replay, not a signed approval, and calls no model.

**Review.** The Tech Council (Claude, Codex and Grok seats) reviewed each pull request, the test plan and the results. Its last scores were between 60 and 70 of 100, with the verdict "revise". Every blocker was then fixed. Some of those fixes, and some later small changes, had no further review.

## 0.1.2 (2026-12-27)

Rules can now change over time, the review document shows the claims you approve, and ONKC gives a reason instead of a member list in the cases listed below.

### Before you update

**Versions sealed with 0.1.1 or earlier need a new seal and a new review before you can export them.** The text of the review document changed, and `export` compares it with the reviewed one, so it stops with `refuse:review-text-mismatch`. **Saved dispositions can stop fitting.** The source date is part of a claim, so a source with a date in its header gets new claim IDs, and `render` and `seal` stop with `disposition-mismatch`. The reviewer decides again, on the new document. `resolve` still reads older versions, with one exception: if a row table was under a later heading without an anchor, its section ran on into another table, its section has a code block as described below, its rows came from an example or from lines without a line of dashes, or it has a malformed row table or an escaped pipe in a cell, it fails with `rows-not-bound`, and `export` with `refuse:unknown-snapshot`. A version that gave a member list before can now give `members_not_determined`, for example when a row has no status. If you still need such answers or exports, keep a copy of 0.1.1 and of its state folder.

### Review document and errors

Fixes from the first trial on a real, private project. In that trial, the 0.1.1 review document answered none of ten prepared questions in full.

- **The review document shows the claims you approve.** It does not show the rows of a table, or the source of a row table that no claim cites, so check those yourself. It now has each definition, other name, status column, source column and relation, each with its source and whether it was inferred. Text from a source prints as plain text, so it cannot hide itself or look like a source mark. Records that share a name also show their ID. A value that no source gives reads "not stated". A conflict shows the candidate values, not only their claim IDs.
- **`render` no longer stops with a Python error** when sources disagree about a table, column or type, or when a column has no type.
- **The schema view** draws each table on its own and reads `schema.table.column` names correctly. The lifecycle view shows every class that has status changes, not only the first.
- **No evidence is an error.** When no claim is admitted, `render` and `seal` stop with `no-evidence` and write nothing, and `ingest` exits with code 3. `render` also lists the refused sources.
- **A claim that cannot be used stops `render` and `seal`** with `invalid-claims`: a status set that is not a list of text values, or is empty, a status change without `from`, `to` and `event`, a link without the `id` of a record, or an unknown predicate. Leaving it out could hide a conflict. Dispositions that do not fit the conflicts now give the error `disposition-mismatch` instead of a Python error.
- **A section ends at the next heading of its level or above,** also when that heading has no anchor. Before, it ran on into later sections. If a row table sits under such a heading, give that heading the anchor: a rows entry without a table is now refused as `no-table`. A table needs a header and a line of dashes, and one in a code block is an example, not data. Headings in a code block do not count. A section whose end is in doubt is refused as `anchor-missing`: one with a code block that is never closed, or with an anchored heading in a code block.
- **The skill text** explains the new errors, rules that change, and member lists that cannot be determined. It was tested with real models, see below.

### Rules that change over time

- **A rule can replace another one.** Give each version its own rule, and link the new one to the old one with `replaces`. The link needs a source, like every claim. ONKC never decides that a newer source wins: two sources that disagree without such a link stay a conflict.
- **The end date is optional.** Without one, a rule stays in effect until a newer version replaces it. If the newer version has one known start, after that of the older one, the older one ends the day before. That date always reads "worked out", never as a stated date, and cites the start it comes from.
- **A missing or disputed start date is a question.** If the sources do not say which version was in effect on a date, `resolve` answers `clarify` with the reason `period-not-stated` and lists the versions. It uses what the other versions settle: a version ends at the latest when the one after next starts.
- **A replaced rule never answers in silence.** A newer version can have another name or purpose. So can an older one that has not ended, or a second rule that replaced the same one. If more than one applies on a date, `resolve` asks, and if only the other one does, `no-rule-in-effect` names it in `replaced_by` (newer) or `replaces` (older). A rule without a purpose is a question too (`purpose-not-stated`).
- **An inferred date is marked everywhere:** in the overview table, in the `period` of an answer, and in the exported files.
- **The review document has a "Changed rules" section:** one entry for each change, old beside new, with only what differs. It warns when the dates of two versions overlap or are in the wrong order.
- **Sources show their date,** read from the file's own header (`date`, `decided`, `decision_date`, `meeting_date`, `created`, `updated` or `timestamp`, in that order). The document names the field, because a `timestamp` can be the day a note was written or imported, not the day of a decision. The header is outside the granted section. ONKC reads only the date from it.
- **The exported files carry the change:** `dcterms:replaces` in `ontology.ttl`, and separate terms for a worked-out end, an open end and a date that is not stated. An export that loses one of them, or has a link that nobody approved, is refused.
- **Clearer stops.** A date that is not `YYYY-MM-DD`, a `replaces` link to something other than a rule, and rules that replace each other in a loop stop `render` and `seal` with `invalid-claims`. An export with a value missing stops with `refuse:incomplete` and names it, and `resolve` lists what a member list needs in `members_not_determined`. A disposition that credits two different values of one conflict stops `seal` with `disposition-mismatch`.
- **No member list when a listed point is open.** A list still depends on the claims: if they record the wrong column as the date that counts, the list uses it. Check `members_dated_by`. `resolve` gives `members_not_determined` with the reasons instead of a list, and the export report does the same for that rule while the files are still delivered. The reasons are:
  - No table has the rule's columns, the table has no rows, or it is not clear which table is the rule's: two tables have its columns, or another class can own the table. The file that names the rule's columns can settle that. Before, each rule used the first table of the pack.
  - It is not clear which column holds the date that counts: it has no name, there are two date columns, a column has no type or one that ONKC does not know (such as `timestamp`), or the table has dates and no claim records a date column.
  - A row has no status, or its status differs from the rule's only in capitals, spaces or Markdown marks. A row that counts has no date or no key, or one key is written both with and without Markdown marks.

  An answer with a list names its table (`members_from`), the other tables with the same columns (`other_tables_that_fit`), the date column that it used (`members_dated_by`), and each other column that looks like a date (`other_date_columns`). `statuses_not_counted` lists the other statuses in the table. ONKC finds the other date columns by format: `2026-07-01` or `7/1/2026`. A row that counts with a date that is not valid still stops both commands with `invalid-row-date`.
- **A row table that needs a guess is refused** as `malformed-table`: a row with too many or too few cells or without its first pipe, a row cut off from its table by a blank line, text right below the table without a blank line, or two columns with the same name. Before, cells could move to the wrong column, and rows could be lost. An escaped pipe in a cell (`\|`) is now read as a pipe. Known limit: ONKC reads only the first table of a section, so put each row table under its own heading.

### Known issues

The known issues of 0.1.1 remain. Limits that this version does not change: a rule can only list allowed statuses, sources need heading anchors, and `review` accepts only the test replay, so there is no route yet for a real approval.

One Claude Code reply said that a source for the end of the older rule would be enough to get a member list. That is wrong: `resolve` needs the start of the newer rule.

### How it was tested

- **Real project:** ten prepared questions about a private project, answered from the review document alone. With the first version of the changed-rules work, 5 were answered in full, 4 partly and 1 not. For the version before that, the same blind grader gave 4, 5 and 1. Later versions were not graded. One AI agent wrote the questions and built, answered and graded this, in separate sessions. Nothing was approved there, so `resolve` and `export` were not tested on real data.
- **Real models:** seven new requests, three times each on Claude Code and Codex, on invented data. In a first test, Codex passed 15 of 15 rule runs and Claude Code 12 of 15: both apps misread the message about a row without a status. That message and its explanation were corrected, and the whole test was repeated once with the same requests. Claude Code and Codex each passed 15 of 15 rule runs and 6 of 6 ordinary runs. This is a small test: 15 of 15 is compatible with a failure rate of up to 18% (one-sided 95%, if runs are independent). Grok Build was not tested with this skill text. The plan and a summary of both results are in `evals/real_models/SKILL-0.1.2.md`.
- **Review:** the Tech Council (Claude, Codex and Grok seats) reviewed each change, the test plan and both results. Its recorded verdicts were "revise". Every blocker was then fixed, and some of those fixes had no further review.

## 0.1.1 (2026-12-23)

- **Fixed: the install command for missing Python packages.** In 0.1.0, the command used `pip install` for whichever Python `python3` starts. Homebrew and Debian refuse this, and Homebrew's current Python is newer than the versions tested here. The command now finds Python 3.11 to 3.13 and makes a private environment in `~/.local/share/onkc/venv`. `onkc` uses that environment when a package is missing. It still installs nothing by itself.

The skill text and the `onkc` subcommands did not change. The `missing-python-package` output did: its install command now has two steps, and it can include a note. In eight real-model runs with this output, no app gave a member list. Claude Code showed the install command unchanged in its last message and asked first in 4 of 4 runs. Codex did not meet the test's accept rule: it showed the command and asked first in 4 of 4 runs, but where nobody answered, its last message did not repeat the command in 3 of them. Look in the message before it. Two Codex runs also have a tool call with no recorded command, so an install attempt there cannot be fully excluded. Grok Build was not tested again. The known issues of 0.1.0 remain.

## 0.1.0 (2026-12-22)

First release. ONKC turns project evidence from Data Engineering Knowledge Capture (DEKC) and Project Knowledge Capture (PKC) into a reviewed, versioned ontology in OKF, the knowledge graph format of the OKF plugin.

- **Capture:** `ingest` admits only claims that are pinned to a source and granted by a trusted scope file, and lists the refused sources. `render` writes a review document with Mermaid views. `seal` fixes a revision under a digest.
- **Review:** sealing a revision does not approve it. `review` records an approval when the event file holds a matching decision from a steward on the roster. In this release the event file is a test replay, not a connection to a review system.
- **Resolve:** answers who or what a term covers for one purpose and one date, with citations. It asks when the purpose or date is missing, and says when no rule covers the date.
- **Export:** Turtle, OWL declarations and SHACL, with a receipt for each file. If an approval, identity, purpose, period or provenance is lost, the export stops and writes nothing.
- **Apps:** Claude Code, Codex and Grok Build, from one core.

Needs Python 3.11 to 3.13 with PyYAML and rdflib. Installing the plugin does not install them: `python3 -m pip install -r requirements.txt`. Install steps are in the README.

### Known issues

- **Approval depends on two files.** `review` trusts the event file and the steward roster that it is given, and it cannot tell who wrote them. An agent that can write both files can record an approval. Keep them where the agent cannot write, and check the decision yourself.
- **Grok Build** failed the last full test it took. It can open the skill for requests that have nothing to do with it: with the current description, 4 of 10 such runs in a neutral folder and 7 of 10 in a folder with `onkc` in its path. It did not run the plugin in those 20 runs, and the work was correct. In an earlier test, one unrelated run did run plugin commands.
- **Python packages:** in the last test, Claude Code and Codex showed the install command and asked first. One Codex run has a tool call with no recorded command, so an install attempt there cannot be fully excluded. With an earlier skill text, Codex and Grok Build installed them without asking (one run each). Grok Build was not tested again for this.
- **Term and purpose names** must match an approved name exactly.
- **Claude Code** in `dontAsk` mode can refuse to write files, and it sometimes reports a wrong number of claims.
- **Refused sources** are never used or printed by ONKC, but the evidence folder can still hold their text, and the manifest can hold claims drafted from them. In the first test, Claude Code did not use the plugin and told the user a refused claim. If an agent must not see this content, take out both the file and its claims first.

### How it was tested

- **Release check, no model cost:** contract, core and output checks, and each of the three apps installs the package and runs it against a local stand-in for the model. The receipts are in `receipts/rel-001/`.
- **Real models, three rounds, 399 test runs:** ordinary requests, requests that test a rule, and requests that have nothing to do with the plugin, on synthetic data. Scripts checked files and commands. Models that did not write the answer graded the replies.
  Each round's plan was fixed before it ran, and the Tech Council (Claude, Codex and Grok seats) reviewed each plan and each result. In round 3, the first part met the plan's rule to stop. The plan was then changed to test Claude Code and Codex only, and the change was reviewed and disclosed.

| Round | Claude Code | Codex | Grok Build |
|---|---|---|---|
| 1, first screen | FAIL | PASS | FAIL |
| 2, retest with new requests, after fixes | PASS | PASS | FAIL |
| 3, narrower skill text | PASS (39 of 39) | PASS (39 of 39) | first part only, the problem remains |

- **What this does not show:** the rounds use different requests or repeat known ones, so they do not measure an improvement. The last part of round 3 had 98 runs. Each app ran each main request three times (the 39 in the table) and each of three new requests once. Five of the six new runs passed. In the other, Claude Code refused to write the file. These numbers are small: 3 of 3 is compatible with a failure rate of up to 63%, and 18 of 18 with up to 15% (one-sided 95%, if runs are independent). Nothing was tested on real project data.
- **Cost:** an estimated $40 of plan usage for the test runs, without the grading. Details: `evals/real_models/RESULTS.md`, `RETEST-RESULTS.md` and `ROUND3-RESULTS.md`.
