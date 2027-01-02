# A folder for the agent

An incoming evidence folder can hold sources that the [source list](source-list.md) does not grant. ONKC refuses them, but an agent with a file tool can still open them, and the manifest repeats the claims drafted from them. `onkc prepare` makes a new folder without either one. **Run it yourself, before you start the agent.**

## Steps

1. Put the incoming folder outside the project, in a place that the agent cannot read. See [the limits](#what-this-does-not-protect-against).
2. Commit the source list in the project, as [described](source-list.md#set-it-up).
3. In the project, make the new folder:

   ```bash
   onkc prepare --manifest ~/incoming/manifest.json --fixture-root ~/incoming --out pack
   ```

4. Read the report. `refusals` names each refused source and the reason. `other_sections` lists anchored sections that the agent can read although no grant names them for the file as it is now. `records_left_out` is the number of records that are not in the new manifest, see below.
5. Start the agent in the project, and give it `pack/manifest.json` and `pack`. Use only the new folder in all later steps, also for the review document. `ingest` still lists the refused sources.

If a source or the source list changes, make another folder. `prepare` never changes an existing one.

## What is in the new folder

- **The file of each source that ONKC can use,** with the same bytes and the same path.
- **A new `manifest.json`** with the claims of those sources. It has `"schema_version": 2`, which ONKC 0.2.0 and earlier do not read. Its `refused` list gives the entry ID, the reason and an opaque reference of each source that was left out. It has no path, source ID, file hash or claim of that source.

Nothing else is copied: no file that the manifest does not list, no record (an item in `subjects`) without a copied claim that names it, and no extra field of an entry, a claim or a record. A record without a claim can come from a refused source. The review document and the digest therefore can differ from those of the incoming folder. The value of a copied claim is not changed. A granted source that ONKC cannot use, for example because its hash changed, is refused too. Its file is copied only if ONKC can use another granted section of it.

The new folder has no `review/` folder. The reviewed revision in the repository needs one, beside the new manifest, before you run [`onkc approve`](approvals.md).

The `refused` list is a record, not a lock. ONKC checks its form each time, but **it cannot tell if somebody deleted, changed or added a row.** Keep the report from step 4 if you need to compare.

Entry IDs are copied as they are. Do not put anything confidential in one.

## Files are copied whole

A grant names one section, but it also names the hash of the whole file, and ONKC checks that hash each time. It therefore cannot cut a section out.

- If the manifest lists a section of a copied file and no grant names it for the file as it is now, `prepare` stops with `refused-section-in-a-granted-file` and writes nothing. This also happens when a file changed and only some of its grants were updated. Grant the section too, or put it in a file of its own and remove its old entry, then pin and grant the changed file again. A section inside a granted section needs its own grant if the manifest lists it.
- If a refused entry leads to no file, `prepare` also stops when a copied file has a section with the same anchor and no grant.
- If a copied file has another anchored section without a grant, and the manifest does not list it, the file is copied, and `other_sections` names that section. If two sections have the same anchor, a grant covers only the first, and `other_sections` names the anchor. Text without an anchor is not reported.

A sealed version also keeps the whole file for each row table, because ONKC checks the rows against it. The file is in the state folder, not in an export.

## Errors

Each of these stops `prepare` with exit code 2, and no folder is made.

| Error | Meaning |
|---|---|
| `output-exists` | `--out` already exists |
| `output-parent-missing` | The folder that should hold `--out` does not exist |
| `output-not-in-a-project` | `--out` is not in a Git repository that works and belongs to you |
| `output-inside-evidence` | `--out` is in the incoming folder |
| `incoming-in-the-project` | The incoming folder or its manifest is in the project, or you gave a path through a link there |
| `names-too-similar` | Two granted files with different content have names such as `note.md` and `Note.md` |
| `invalid-json` | The manifest is not one JSON object, or uses a key twice |
| `invalid-manifest` | The manifest has an unknown version or a damaged `refused` list, or a part with a missing or wrong field. `where` names the part |
| `refused-section-in-a-granted-file` | See above. `entries` names the refused entries |
| `no-evidence` | No source can be used |

The errors that start with `scope-` are about the [source list](source-list.md#what-onkc-refuses). For `prepare`, the project is the one that holds `--out`. With the locked list of the invented example there is no project, so `prepare` does not check where the incoming folder is.

## What this does not protect against

**An agent that runs on the same computer under your login can still read the original folder.** `prepare` does not lock it. A shell command can open any file that you can open, unless the agent's sandbox blocks it. Use one of these:

- Keep the incoming folder on another computer, or under another user account, and give the agent's computer only the new folder.
- Run the agent in a container or a virtual machine that has only the project.
- Block the incoming folder in the sandbox of the agent's app, for shell commands as well as for file tools.

Then check it: ask the agent to list the incoming folder. It must fail.

**`prepare` checks only the two paths that you give it.** It does not search the project for copies or links. It also accepts an incoming folder in an outer repository, if the project is a repository inside that one.

**A refused source that was ever committed to the project is still in its Git history.** Backups, search indexes and earlier agent sessions can hold a copy too.

**A granted source can quote a refused one.** ONKC does not compare their texts.
