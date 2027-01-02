# Touch ID approvals

This is the optional, stricter way to approve. By default, [an accepted record in Git](approvals.md) is enough, and that page says how to require Touch ID.

With it, an approval counts when a steward signed it with a hardware key. ONKC checks the signature again each time it reads a version. No real approval has been made with it yet. With throwaway keys on a Mac, a touch gave a valid signature. In five prompts that were to be canceled or left alone, macOS also gave one, most likely because a finger was on the sensor. In one later prompt that nobody touched, it gave none. A click on Cancel in the Touch ID prompt is not tested.

## Set up a steward on a Mac

You need macOS with Touch ID. Do these steps yourself, not through an agent.

1. In System Settings, look at the enrolled fingerprints. Treat each finger that is enrolled for your account as one that can sign, and remove those that are not yours.
2. Make the key. The private half stays in the Mac's Secure Enclave.

   ```bash
   sc_auth create-ctk-identity -l onkc -k p-256-ne -t bio
   ```

3. Write the key file into a new private folder. Take the hash of the key from the list, so that no other key is offered. When it asks for a PIN, press Return.

   ```bash
   sc_auth list-ctk-identities
   mkdir -m 700 ~/.onkc && cd ~/.onkc &&
   KEYCHAIN_CERTIFICATES=<hash> /usr/bin/ssh-keygen -K -w /usr/lib/ssh-keychain.dylib -N ""
   ```

   This writes `id_ecdsa_sk_rk` and `id_ecdsa_sk_rk.pub`. The first one only points to the key in the Mac. Give its path to `--key`.
4. Write `stewards.json` as described under "The steward list" below, with the first two parts of the `.pub` file as the public key. Check it, and then install it:

   ```bash
   sudo mkdir -p -m 755 /etc/onkc
   sudo install -o root -g wheel -m 644 stewards.json /etc/onkc/stewards.json
   ```

If the Mac is lost, remove the key from the list on each computer that has one. The key cannot be copied to another Mac: make a new one there.

## Approve a revision

```bash
onkc approve --repository owner/name --pr 7 --path packs/enrollment \
  --fixture-root evidence --state .onkc --steward <id> --key <key file>
```

1. ONKC reads `manifest.json`, `review/dispositions.json` and `review/ontology.md` in `--path` from GitHub, at the latest commit of the pull request. It takes the sources from the local evidence folder, where each must have the hash that the revision names and a grant in the [source list](source-list.md) of the project that holds that folder.
2. It stops here if the review document differs from the claims, a conflict is open, the steward or key is not on the list, or the pull request is closed or comes from a fork.
3. It opens the review document at that commit in the browser, and a window with the repository, pull request, author, target branch, folder, full commit, full fingerprint, ontology ID, title and row tables. It also shows the project of the source list and who last changed the list, with a warning if that project is inside another repository. The buttons are Cancel (the default), Return for changes, and Approve.
4. After a click on Approve or Return for changes, macOS asks for Touch ID. Without a touch, ONKC stops after two minutes and says that nothing was approved. The Touch ID window can stay open then, because it belongs to macOS. Click Cancel in it.
5. ONKC checks the signature and reads the pull request again. If a new commit arrived by then, nothing is stored. Otherwise ONKC stores the signed decision and posts a copy as a comment. A commit that arrives a moment later is not seen, but the decision always names the commit that the window showed. The copy has no content of the ontology, only the fingerprints and the names above.

It needs macOS, and a GitHub login: `GH_TOKEN`, `GITHUB_TOKEN`, or the `gh` program. The key file is the one that `ssh-keygen -K` writes for the key. Use `-N ""` with it: a key file with a passphrase cannot be used here. For real content, use a private repository: the window says `PUBLIC` if it is not.

Start it only when the steward is at the computer and expects it. The window waits ten minutes, and the Touch ID prompt two.

## What is signed

One decision covers one repository, pull request, commit and digest:

```json
{"envelope": "onkc.signed-decision/1",
 "statement": {"schema": "onkc.decision-statement/1", "repository": "owner/name", "pr": 7, "head": "<commit>",
               "snapshot_digest": "<digest>", "tables_digest": "<digest>", "author": "<GitHub login>", "decision": "approved", "steward": "<id>", "decided_at": "2026-12-01T10:00:00Z"},
 "signature": "-----BEGIN SSH SIGNATURE-----..."}
```

`tables_digest` names the row tables, which the snapshot digest does not cover: it is the SHA-256 of the RFC 8785 JSON of each table's name and source pin. If a table is removed or added, the version is refused with `tables-changed`.

`author` is the GitHub login that opened the pull request. An agent that uses your login has your name there.

`decision` is `approved`, `returned` or `rejected`. The signature is made with `ssh-keygen -Y sign -n onkc-approval-v1` over the RFC 8785 JSON of the statement. The decision ID is the SHA-256 of the same bytes.

For one digest the latest decision counts, and a no wins over a yes with the same time. A no to a newer version leaves the older approved one in use.

At each read, ONKC also works out the open conflicts from the sealed claims, and writes the review document again to compare it with the one that was approved. An ONKC update that changes the text of the review document therefore needs a new approval.

## The steward list

`/etc/onkc/stewards.json` holds the people who can approve. The file and each folder above it must belong to root, and nobody else may have write permission. No option or environment variable points to another file. While the list is on a computer, every ontology needs a signature there, unless `"record_is_enough": ["<ontology ID>"]` in the list names it.

```json
{"schema": "onkc.stewards/1",
 "stewards": {"<id>": {"public_keys": ["sk-ecdsa-sha2-nistp256@openssh.com AAAA..."], "repositories": ["owner/name"]}},
 "withdrawn": ["<decision ID, or the digest of a version>"]}
```

- The file and its own folder must not be links, and on macOS nothing on the path may have an access control list. On Linux, ONKC refuses an access list (POSIX ACL) that lets someone else write, because it shows in the group permissions. It does not see the access lists of a network file system (NFSv4).
- Only keys of the type `sk-ecdsa-sha2-nistp256@openssh.com` are accepted. A Touch ID key has this type. ONKC cannot check that the private half of a key is really in hardware, because a program can make a key of this type too. Make the key yourself, and put only that one on the list. ONKC also needs the touch flag in each signature, because `ssh-keygen -Y verify` accepts a signature without one.
- To withdraw a version, add its digest to `withdrawn`. This ends each approval of it, also one that comes later. A decision ID ends only that one decision, so another approval of the same version still counts.
- To stop trusting a key, remove it. Each decision made with it stops counting, also a rejection. If that steward rejected a version that another one approved, add the digest of the version to `withdrawn`.
- To need a second person, add `"second_person": ["owner/name"]`. A steward then cannot decide on a pull request that their own login opened. Each steward of that repository needs `"github": "<login>"`. Capitals make no difference here. A repository that no steward has is a mistake in the list, so when you remove its last steward, also remove it from `second_person`. ONKC cannot see a misspelled login. The rule looks at who opened the pull request, not at who wrote its commits, and `verify-export` does not check it.
- A list with a mistake, an unknown field or a repeated name is not used at all, and nothing is approved.

## Tests

The test replay (`onkc review`) works only in a state folder made with `seal --test-state`. Each answer and export from such a folder has `"approval": {"kind": "test"}`, and the exported `ontology.ttl` has the status `test-approved` in place of `approved`. `declarations.ttl` and `shapes.ttl` say nothing about an approval.

## Check an export from someone else

`onkc verify-export --export <folder> --public-key <file>` checks the signature, the sealed content, `ontology.md`, the three Turtle files and the approval in `receipts/export.json`. It also finds files that ONKC did not write, except `.DS_Store`. It does not check the rest of `receipts/export.json`, such as its member lists, or the reports on each file (`receipts/*.ttl.json`). Get the public key from the steward, not from the export. Use the ONKC version that made the export: another version can write the same content differently, which shows as `changed-file` or `review-text-mismatch`.

The sealed content (`receipts/sealed.json`) holds each claim and the path of each source, so share an export only with people who may see those. It does not hold the rows of a table.

## What this does not protect against

- **A person who touches the sensor for the wrong prompt.** Touch it only for an approval that you expect.
- **A prompt from another program.** A signature shows that somebody touched the sensor. It does not show that somebody clicked Approve: another program that runs as you can ask for its own touch at the moment when you expect the one from ONKC, and sign something else with it. If a prompt comes before your click, or a second one comes, cancel it. If you already touched the sensor for one that you did not expect, remove the key from the steward list and make a new one: ONKC cannot show you what was signed.
- **A false window.** A program that runs as you can show a window that looks like this one, or give ONKC a false `gh` or certificate list. Compare the commit in the window with the one on GitHub.
- **Changed software.** A program that runs as you can change ONKC itself on that computer, and a program that runs as root can change the steward list. Another person can check an export with their own copy.
- **Lines removed from the log.** A program that can write the state folder can remove a later rejection or the newest approval, and the older approval then counts again. To end an approval for good, use `withdrawn`.
- **A different project in the folder.** Each answer names the repository of its approval: check it. If the approvals in one folder are for more than one repository, ask for a version by its digest. There is no current one.
- **A lost steward list.** Without `/etc/onkc`, a policy file and a signed decision, ONKC cannot know that a project needs Touch ID. [Approvals](approvals.md#require-touch-id) says how to guard against that.
- **A folder marked as a test.** A program can add `TEST-STATE` to a folder. Its real approvals then stop counting, and its answers say `test`.
- **A late withdrawal.** A person who holds an earlier export does not see it, or that a key was removed from the list.

## Reasons that a line does not count

`status` lists them as `approval_problems`, and `resolve` does so when nothing is approved.

| Reason | Meaning |
| --- | --- |
| `no-steward-list`, `steward-list-not-protected`, `steward-list-unreadable`, `bad-steward-list`, `unsupported-system` | The steward list cannot be used, so nothing counts |
| `not-signed`, `malformed-decision`, `unreadable-line` | The line is not a signed decision |
| `not-a-steward`, `not-a-steward-here`, `second-person-needed` | The list does not name this person, or not for this repository, or the steward opened the pull request |
| `bad-signature`, `no-touch` | The signature does not fit the statement and the keys, or was made without a touch |
| `several-repositories` | The approvals are for more than one repository, so no version is the current one |
| `withdrawn`, `decided-in-the-future` | The approval was withdrawn, or its time has not come |
| `cannot-check-signature` | `/usr/bin/ssh-keygen` is missing or did not answer, or the steward has too many keys. Nothing counts until it works |

## Errors of `onkc approve`

With each of these, nothing was approved.

| Error | Meaning |
| --- | --- |
| `canceled`, `no-signature` | The steward did not decide, or gave no touch |
| `prompt-timed-out` | Nobody touched the sensor in two minutes. Click Cancel in the Touch ID window if it is still open |
| `stale-head` | A new commit arrived during the decision. Start again |
| `review-text-mismatch`, `open-conflict`, `unreadable-revision`, `invalid-json`, `invalid-manifest`, `unsupported-number`, `invalid-claims`, `no-evidence`, `disposition-mismatch` | The revision is not ready. Correct it in the pull request |
| `evidence-not-in-a-project`, `git-missing`, and each error that starts with `scope-` | There is no [source list](source-list.md) that counts, or `--scope` names another file |
| `withdrawn` | The steward list withdraws this version |
| `no-key`, `key-not-on-the-list` | The key file is missing or not one, or its key is not on the list |
| `another-key-in-the-pub-file` | The `.pub` file beside the key file is for another key, and `ssh-keygen` would use it. Remove it |
| `key-has-a-passphrase`, `key-file-not-private` | `ssh-keygen` would not use the key file. Write it again with `-N ""`, or run `chmod 600` on it |
| `no-approve-window`, `test-state`, `state-folder-not-writable` | This is not a Mac, or the state folder is for tests or cannot be written |
| `not-found`, `repository-moved`, `another-repository`, `pull-request-not-open`, `pull-request-from-a-fork`, `bad-path`, `bad-pull-request` | The pull request or the path is not usable. `another-repository` also means that capitals differ |
| `not-signed-in-to-github`, `github-refused`, `github-unreachable`, `unexpected-answer`, `file-too-large` | GitHub did not give the files |
| A reason from the table above | The steward list or the decision is not valid |
