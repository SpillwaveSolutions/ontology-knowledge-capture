# REL-001 offline conformance

This runbook repeats the REL-001 release gate on Claude Code, Codex and Grok Build with no network. A second operator should get the same semantic digest and export bytes.

## What a host run proves

`./scripts/conformance host <name>` starts the real host binary and lets it do the work:

1. Build one package from the checkout and unpack it into a private folder.
2. Create an empty profile, then install and list the plugin with the host's own `plugin` commands.
3. Start the host three times, for capture, resolve and export. The host finds the installed plugin, expands its command or skill, and runs the packaged `scripts/onkc` with its own shell tool.
4. Compare what came back through the host with `fixtures/enrollment/v1/expected`.

**The model is not real.** A host needs a model to decide to run a command, and a model needs a provider. A small loopback endpoint (`conformance/loopback.py`) stands in. It takes the plugin root out of the text the host expanded and asks for a fixed list of packaged commands. If the host did not load the plugin, there is no root and the run is blocked. A receipt therefore shows that the package installs, loads and runs in the host. It doesn't show that a real model would choose the right command.

**Codex.** Codex has no plugin commands, so the run activates the packaged skill. Codex also syncs a curated plugin list from GitHub at every start, with no switch to stop it. The private profile points that one URL at an empty local repository. Each receipt lists these under `arrangements`.

## Isolation

- The host and its children cannot reach the network: `sandbox-exec` on macOS, a private network namespace on Linux. A probe inside the sandbox must fail to connect and to resolve a name.
- The only proxy the host knows records and refuses. One recorded attempt fails the run. A direct attempt that ignores the proxy is blocked by the sandbox but not recorded.
- The host gets an allowlist of variables, a private `HOME` and profile, and a dummy API key. On macOS the sandbox also denies the operator's host logins, keychain, SSH and cloud credentials.
- The work folder is under `/tmp` and is removed at the end. Nothing in your own profile changes.

## Prerequisites

- Python 3.11 to 3.13 with `offline/requirements-lock.txt` installed from the verified cache (see `offline/README.md`), plus `git`.
- `claude`, `codex` and `grok` on `PATH`, or named with `--claude-bin`, `--codex-bin` and `--grok-bin`. A receipt records each version and binary SHA-256.
- `ONKC_MMDC` set to mermaid-cli 12.2.0. Set `ONKC_CHROME` if puppeteer has no browser.
- Protégé Desktop at the version pinned in the lock, for the editor receipt.

## Run

```sh
git clone --no-local "$ONKC_LOCAL_MIRROR" onkc-clean && cd onkc-clean
git checkout --detach "$ONKC_IMPLEMENTATION_COMMIT"
git status --porcelain        # must print nothing
. /path/to/venv/bin/activate
./scripts/conformance all --offline
```

One host at a time, or a check of a receipt somebody else recorded:

```sh
./scripts/conformance host codex --offline
./scripts/conformance host verify receipts/rel-001/<commit>/codex.json
./scripts/conformance all --offline --reuse-receipts
```

| Exit | Meaning |
|---|---|
| 0 | Pass |
| 1 | A check failed, a host diverged, or something attempted egress. The check is named. |
| 3 | Blocked: a binary, pin, receipt or sandbox is missing. The host and step are named. |

## Receipts

`receipts/rel-001/<commit>/` holds `claude-code.json`, `codex.json`, `grok-build.json` and `summary.json`. `<commit>` is the implementation commit that was tested, so the receipts themselves land in a later commit. Each host receipt has the bindings (commit, lock, fixture, source and package digests), the host version, every native command with its exit code, every packaged call the host's tool ran, the normalized outcomes and their digest, and each check.

The editor receipt is `evidence/protege/<declarations.ttl SHA-256>.json`. Open the exported `declarations.ttl` in Protégé with the network off, and record the version, the archive SHA-256, and the classes and properties it lists.
