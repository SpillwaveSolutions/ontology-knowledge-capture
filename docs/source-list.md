# The source list

The source list says which sources ONKC may read. Each project has one, in a fixed place: `onkc/evidence-scope.json`, at the top of the Git repository that holds the evidence folder. ONKC takes it from the current commit and uses no other.

## Set it up

1. Put the evidence in a folder of the project's repository, such as `pack/`. The evidence itself does not have to be committed, and can be in `.gitignore`.
2. Write `onkc/evidence-scope.json`. Each grant names one section of one source at one revision:

   ```json
   {
     "scope_id": "enrollment-pilot",
     "actor": "data-engineer-01",
     "grants": [
       {
         "family": "pkc",
         "source_id": "pkc:decision/annual-census",
         "root": "sources",
         "relative_path": "pkc/decisions/census.md",
         "revision": "<SHA-256 of the file>",
         "anchor": "census-rule"
       }
     ]
   }
   ```

3. Check each grant, then commit the file. The person who decides on source access does this, not an agent.

`onkc ingest`, `render`, `seal` and `approve` now find the list on their own. `--scope` is optional and can only name that same file.

A change to a source gives it another hash, so it needs a new grant and a new commit.

## What ONKC refuses

Each of these stops the command with exit code 2, before any source is opened.

| Error | Meaning |
|---|---|
| `scope-not-the-project-list` | `--scope` names another file |
| `scope-not-committed` | The list is missing from the current commit, or the file differs from it. Staging a change is not enough |
| `scope-inside-evidence` | The list is in the evidence folder, for example because the evidence folder is a repository of its own |
| `evidence-not-in-a-project` | The evidence folder is not in a Git repository, or git refuses to read it |
| `scope-unreadable` | The committed list is not valid, or uses a name twice |
| `git-missing` | ONKC cannot run git |

There is one exception. The locked list of the invented enrollment example works from any path, because it grants only pinned, invented sources. ONKC knows it by its hash.

## Who changed the list

`ingest`, `render` and `seal` report `scope_source`: the path, the hash, and the commit, author and date of the last change. A sealed version keeps it. Look at it when you review a revision, and look at that commit if you did not expect a change.

- It is a note, and the version's digest does not cover it. A squash or a rebase gives the same list another commit.
- `"history": "shallow"` means that the clone holds only part of the history, so the last change can be older than the commit shown.
- The author is the name in the commit. Git does not prove who that is.

## What this does not protect against

**Anyone who can commit to the project can widen the list, and an agent that can commit is one of them.** The same is true of somebody who copies the evidence into another repository with another list. ONKC shows the commit, and a person has to notice it. To make this harder, protect the branch and require a review for `onkc/evidence-scope.json`.

The list controls what ONKC reads. It does not stop a program from opening a file in the evidence folder directly.
