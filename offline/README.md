# Offline prerequisites for ONKC REL-001

Every REL-001 check runs without network access. Nothing in this repository downloads a dependency during a check.

## Runtime

- CPython 3.11, 3.12 or 3.13.
- The Python packages in [`requirements-lock.txt`](requirements-lock.txt), installed from a verified local wheel cache with hash checking.

```sh
# once, on a machine with network access
ONKC_OFFLINE_CACHE=/path/to/cache ./offline/make-cache.sh

# on the offline machine (the cache may live outside the checkout)
export ONKC_OFFLINE_CACHE=/path/to/cache
python3 -m venv .venv && . .venv/bin/activate
pip install --no-index --find-links "$ONKC_OFFLINE_CACHE" --require-hashes -r offline/requirements-lock.txt
./scripts/conformance contracts --offline
```

[`cache-inventory.sha256`](cache-inventory.sha256) lists the SHA-256 of every wheel in the cache. `./scripts/conformance contracts --offline` checks the cache against it when `ONKC_OFFLINE_CACHE` is set.

## Tools that are not redistributed

These are local prerequisites. Their exact pins are in `contracts/rel-001/v1/lock.json` under `tools`. A pin marked `open` fails `./scripts/conformance contracts --offline --release` until it is recorded.

| Tool | Pin | Used by |
|---|---|---|
| Protégé desktop | 5.6.x, exact patch and archive SHA-256 open | Ticket C/D: witness that `declarations.ttl` opens offline |
| `@mermaid-js/mermaid-cli` | 12.2.0 (npm integrity in the lock) | Ticket C: render the four review views offline |
| Claude Code, Codex, Grok Build | open, recorded per host by ticket D | Ticket D: clean-profile host receipts |

## Namespace

The lock carries the namespace literal. Until Rick decides Q-011, it is the placeholder `https://onkc.invalid/pilot/`, which is valid for synthetic vectors only and fails the release contract.
