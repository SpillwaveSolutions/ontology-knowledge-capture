"""onkc: semantic core commands (ticket B). Output is JSON on stdout."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .ingest import check_reviewable, ingest
from .okf import write_records
from .pipeline import JsonError, given_dispositions, load_json, records_for, seal_revision
from .prepare import PrepareError, prepare
from .resolve import compare, resolve
from .review import ReviewSource, decide
from .store import Store, StoreError
from .trust import load_scope, stored


def _print(obj) -> None:
    json.dump(obj, sys.stdout, indent=2, ensure_ascii=False, sort_keys=True)
    sys.stdout.write("\n")


def _ids(path: str) -> list[str]:
    return [x.strip().split(",")[0] for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]


def _not_a_test_state(state: str, error: str = "not-a-test-state") -> dict:
    return {"envelope": "onkc.error/1", "error": error, "state": state,
            "note": "This state folder is for real work, and the test replay cannot approve anything there. For a test, "
                    "seal into a new folder with --test-state."}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="onkc", description="Ontology Knowledge Capture semantic core")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def src_args(p):
        p.add_argument("--manifest", required=True)
        p.add_argument("--scope", help="the project's own source list, onkc/evidence-scope.json. ONKC finds it without this option and refuses any other")
        p.add_argument("--fixture-root", required=True)

    p = sub.add_parser("ingest", help="admit authorized, pinned claims as candidates")
    src_args(p)
    p.add_argument("--records-out", help="also write OKF Markdown records here")
    p.add_argument("--dispositions", help="reviewer dispositions.json for the records")

    p = sub.add_parser("prepare", help="copy only the granted sources and their claims to a new folder, before an agent starts")
    src_args(p)
    p.add_argument("--out", required=True, help="the new folder, in the project that holds the source list. It must not exist yet")

    p = sub.add_parser("seal", help="seal a revision and store its snapshot (does not approve it)")
    src_args(p)
    p.add_argument("--review", required=True, help="folder with ontology.md and dispositions.json")
    p.add_argument("--state", required=True)
    p.add_argument("--test-state", action="store_true",
                   help="make --state a folder for tests: only there does the test replay count, and every answer says so")

    p = sub.add_parser("review", help="apply one event of the test replay, in a state folder made for tests")
    p.add_argument("--replay", required=True)
    p.add_argument("--roster", required=True)
    p.add_argument("--event", required=True)
    p.add_argument("--state", required=True)

    p = sub.add_parser("resolve", help="resolve a term by purpose and date from an approved snapshot")
    p.add_argument("--state", required=True)
    p.add_argument("--term", required=True)
    p.add_argument("--purpose")
    p.add_argument("--as-of")
    p.add_argument("--digest", help="a specific approved digest; never falls back")

    p = sub.add_parser("compare", help="compare two rosters by ID, beyond the total")
    p.add_argument("expected")
    p.add_argument("observed")

    p = sub.add_parser("status", help="approved digests and the decision log")
    p.add_argument("--state", required=True)

    a = ap.parse_args(argv)
    if a.cmd == "prepare":
        try:
            _print(prepare(Path(a.manifest), Path(a.fixture_root), Path(a.out), a.scope))
        except PrepareError as e:
            _print(e.report())
            return 2
        return 0
    if a.cmd in ("ingest", "seal"):
        scope, source = load_scope(a.scope, Path(a.fixture_root))
        named = {"scope_source": source} if source else {}
    if a.cmd == "ingest":
        cand = ingest(load_json(Path(a.manifest)), Path(a.fixture_root), scope)
        if a.records_out and cand["claims"]:
            check_reviewable(cand)
            disp = given_dispositions(load_json(Path(a.dispositions)), a.dispositions) if a.dispositions else []
            write_records(records_for(cand, disp), Path(a.records_out))
        _print({k: v for k, v in cand.items() if k != "rows"} | named)
        return 0 if cand["claims"] else 3
    if a.cmd == "seal":
        try:
            snap = seal_revision(Path(a.manifest), Path(a.review), Path(a.fixture_root), scope)
        except StoreError as e:
            _print({"envelope": "onkc.error/1", "error": str(e), "document": str(Path(a.review) / "ontology.md"),
                    "note": "The review document is not the one that ONKC writes for these claims and dispositions, so nothing was sealed. "
                            "Run `render` with the same dispositions and a new path, and compare the two files. The reviewer must read the "
                            "file from `render` before it replaces the other one."})
            return 2
        try:
            store = Store(Path(a.state), test=a.test_state)
        except StoreError as e:
            _print(_not_a_test_state(a.state, str(e)))
            return 2
        store.put({k: snap[k] for k in ("envelope", "digest", "manifest", "blocked", "rows")} | stored(source))
        _print({"envelope": "onkc.sealed/1", "digest": snap["digest"], "blocked": snap["blocked"],
                "refusals": snap["candidates"]["refusals"], "approved": False,
                "test_state": store.test} | named)
        return 0
    if a.cmd == "review":
        store = Store(Path(a.state))
        replay, roster = load_json(Path(a.replay)), load_json(Path(a.roster))
        people = roster.get("principals")
        if not (isinstance(roster.get("stewards"), list) and isinstance(people, dict) and all(isinstance(p, dict) and "kind" in p for p in people.values())):
            raise JsonError(a.roster, "wrong-shape")
        try:
            src = ReviewSource(replay)
            ev = src.events.get(a.event)
            if ev is None:
                _print({"envelope": "onkc.error/1", "error": "unknown-event", "event_id": a.event})
                return 2
            if not store.test:
                _print(_not_a_test_state(a.state))
                return 2
            head_digest = src.prs.get(ev["pr"], {}).get("digest_by_head", {}).get(ev["reviewed_head"])
            if not isinstance(ev["review_id"], (str, int)) or not isinstance(ev["snapshot_digest"], str):
                raise TypeError("the log could not be read again")
        except (KeyError, TypeError, AttributeError, ValueError):
            raise JsonError(a.replay, "wrong-shape")
        try:
            local_snap = store.get(head_digest) if head_digest else None
        except StoreError:
            local_snap = None
        local = local_snap["digest"] if local_snap else None
        try:
            rec = decide(ev, src, roster, local, blocked=bool(local_snap and local_snap.get("blocked")))
        except (KeyError, TypeError, AttributeError, ValueError):
            raise JsonError(a.replay, "wrong-shape")
        store.record(rec)
        _print(rec)
        return 0 if rec["outcome"] in ("approved", "returned", "rejected") else 3
    if a.cmd == "resolve":
        store = Store(Path(a.state))
        try:
            snap, approval = store.read(a.digest)
        except StoreError as e:
            out = resolve(None, a.term, a.purpose, a.as_of, approved=False)
            if str(e) in ("rows-not-bound", "invalid-digest", "snapshot-blocked", "review-text-mismatch", "tables-changed", "stored snapshot fails its digest"):
                out["reason"] = str(e).replace(" ", "-")
            if store.test:
                out["test_state"] = True
            if problems := store.problems():
                out["approval_problems"] = problems
            _print(out)
            return 0
        tables = list(snap.get("rows", {}).values())
        out = resolve(snap, a.term, a.purpose, a.as_of, approved=True, tables=tables)
        _print(out | {"approval": approval})
        return 0
    if a.cmd == "compare":
        r = compare(_ids(a.expected), _ids(a.observed))
        _print(r)
        return 0 if r["equal"] else 1
    if a.cmd == "status":
        store = Store(Path(a.state))
        _print({"envelope": "onkc.status/1", "approved": store.approved(), "current": store.current(),
                "test_state": store.test, "approval_problems": store.problems(), "decisions": store.decisions()})
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
