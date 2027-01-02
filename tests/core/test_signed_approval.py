"""Signed approvals: every way to forge, copy or revive one must be refused, at every read."""
import copy
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "tests")]

import onkc  # noqa: E402
from conformance import outputs as O  # noqa: E402
from core import signed, stewards  # noqa: E402
from core.canon import digest, sha256_hex  # noqa: E402
from core.ingest import ingest  # noqa: E402
from core.pipeline import load_json  # noqa: E402
from core.snapshot import build_records, seal  # noqa: E402
from core.store import Store, StoreError  # noqa: E402
from software_key import SoftwareKey  # noqa: E402

REPO, PR, HEAD = "example/ontology", 7, "a" * 40
WHERE = {"repository": REPO, "pr": PR, "head": HEAD}
KEEP = ("envelope", "digest", "manifest", "blocked", "rows")


@pytest.fixture(scope="module")
def keys(tmp_path_factory):
    d = tmp_path_factory.mktemp("keys")
    return SoftwareKey(d, "steward"), SoftwareKey(d, "other")


@pytest.fixture(scope="module")
def snap():
    s = O.sealed("a")
    return {k: s[k] for k in KEEP}


class World:
    def __init__(self, tmp, key, snap):
        self.tmp, self.key, self.snap = tmp, key, snap
        self.file = tmp / "etc" / "stewards.json"
        self.file.parent.mkdir(mode=0o755)
        self.list = {"schema": "onkc.stewards/1", "withdrawn": [],
                     "stewards": {"steward-01": {"public_keys": [key.public], "repositories": [REPO]}}}
        self.save()
        self.store = Store(tmp / "state")
        self.store.put(snap)

    def save(self, text=None):
        self.file.write_text(json.dumps(self.list) if text is None else text)
        self.file.chmod(0o644)

    def sign(self, key=None, flags=1, namespace=signed.NAMESPACE, **change):
        d = change.get("snapshot_digest", self.snap["digest"])
        try:
            tables = signed.tables_digest(self.store.get(d))
        except StoreError:
            tables = "d" * 64
        st = signed.statement(**{"tables_digest": tables, "decision": "approved", "steward": "steward-01", "snapshot_digest": self.snap["digest"],
                                 "decided_at": "2026-12-01T10:00:00Z", "author": "someone", **WHERE, **change})
        return signed.record(st, (key or self.key).sign(signed.statement_bytes(st), namespace, flags))

    def by_hand(self, *records):
        for r in records:
            self.store.record(r)

    def reasons(self):
        return [p["reason"] for p in self.store.problems()]


@pytest.fixture
def world(tmp_path, keys, snap, monkeypatch):
    monkeypatch.setattr(stewards, "PATH", tmp_path / "etc" / "stewards.json")
    monkeypatch.setattr(stewards, "TOP", tmp_path)
    monkeypatch.setattr(stewards, "OWNER", os.getuid())
    return World(tmp_path, keys[0], snap)


def refused(world, reason):
    assert not world.store.is_approved(world.snap["digest"])
    with pytest.raises(StoreError, match="snapshot-not-approved"):
        world.store.read_approved(world.snap["digest"])
    assert reason in world.reasons()


# ---------------------------------------------------------------- one valid approval

def test_a_signed_approval_is_read(world):
    rec = world.sign()
    world.store.add_signed(rec, WHERE)
    assert world.store.read_approved()["digest"] == world.snap["digest"]
    assert world.store.approval(world.snap["digest"]) == {
        "kind": "signed", "steward": "steward-01", "author": "someone", "decided_at": "2026-12-01T10:00:00Z",
        "decision_id": signed.decision_id(rec["statement"]), **WHERE}
    assert world.store.problems() == []


def test_adding_the_same_decision_twice_keeps_one_line(world):
    rec = world.sign()
    world.store.add_signed(rec, WHERE)
    world.store.add_signed(rec, WHERE)
    assert len(world.store.decisions()) == 1


# ---------------------------------------------------------------- forged and copied

def test_a_line_added_by_hand_does_not_approve(world):
    world.by_hand({"outcome": "approved", "review_id": 1, "snapshot_digest": world.snap["digest"]})
    refused(world, "not-signed")


@pytest.mark.parametrize("field,value", [
    ("repository", "example/another"), ("pr", 8), ("head", "b" * 40), ("snapshot_digest", "c" * 64),
    ("decided_at", "2026-12-01T10:00:01Z"), ("steward", "steward-02"), ("tables_digest", "c" * 64), ("author", "another")])
def test_a_signature_copied_to_another_statement_does_not_count(world, field, value):
    entry = world.list["stewards"]["steward-01"]
    entry["repositories"].append("example/another")
    world.list["stewards"]["steward-02"] = {"public_keys": [SoftwareKey(world.tmp, "two").public], "repositories": [REPO]}
    world.save()
    rec = world.sign()
    rec["statement"][field] = value
    world.by_hand(rec)
    refused(world, "bad-signature")


def test_a_return_cannot_be_turned_into_an_approval(world):
    rec = world.sign(decision="returned")
    rec["statement"]["decision"] = "approved"
    world.by_hand(rec)
    refused(world, "bad-signature")


def test_a_key_that_is_not_on_the_list_does_not_count(world, keys):
    world.by_hand(world.sign(key=keys[1]))
    refused(world, "bad-signature")


def test_a_person_who_is_not_on_the_list_does_not_count(world):
    world.by_hand(world.sign(steward="guest-01"))
    refused(world, "not-a-steward")


def test_a_steward_of_another_repository_does_not_count(world):
    world.by_hand(world.sign(repository="example/another"))
    refused(world, "not-a-steward-here")


def test_a_signature_without_a_touch_does_not_count(world):
    # ssh-keygen accepts this one, so ONKC checks the flag itself.
    world.by_hand(world.sign(flags=0))
    refused(world, "no-touch")


def test_a_signature_for_another_purpose_does_not_count(world):
    world.by_hand(world.sign(namespace="git"))
    refused(world, "bad-signature")


@pytest.mark.parametrize("change", [
    lambda r: r.update(signature="nonsense"), lambda r: r.update(signature=None), lambda r: r.pop("statement"),
    lambda r: r["statement"].update(extra=1), lambda r: r["statement"].update(pr=True),
    lambda r: r["statement"].update(pr=1.5), lambda r: r["statement"].update(decided_at="yesterday"),
    lambda r: r["statement"].update(steward="*"), lambda r: r["statement"].pop("head")])
def test_a_malformed_decision_is_reported_and_does_not_count(world, change):
    rec = world.sign()
    change(rec)
    world.by_hand(rec)
    refused(world, "malformed-decision")


def test_a_broken_line_does_not_hide_a_valid_approval(world):
    world.store.add_signed(world.sign(), WHERE)
    with world.store.log.open("a") as f:
        f.write("{not json\n[]\n")
    assert world.store.is_approved(world.snap["digest"])
    assert world.reasons() == ["unreadable-line", "unreadable-line"]


def test_an_approval_from_the_future_does_not_count(world):
    world.by_hand(world.sign(decided_at="2999-01-01T00:00:00Z"))
    refused(world, "decided-in-the-future")


def test_a_fake_ssh_keygen_on_the_path_is_not_used(world, monkeypatch):
    fake = world.tmp / "bin" / "ssh-keygen"
    fake.parent.mkdir()
    fake.write_text("#!/bin/sh\nexit 0\n")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{fake.parent}:{os.environ['PATH']}")
    rec = world.sign()
    rec["statement"]["pr"] = 8
    world.by_hand(rec)
    refused(world, "bad-signature")


def test_without_ssh_keygen_nothing_is_approved(world, monkeypatch):
    world.store.add_signed(world.sign(), WHERE)
    monkeypatch.setattr(signed, "SSH_KEYGEN", str(world.tmp / "missing"))
    refused(world, "cannot-check-signature")


def test_a_program_cannot_swap_the_trusted_keys_while_ssh_keygen_starts(world, keys, monkeypatch):
    forger, run = keys[1], subprocess.run

    def attacked(args, **kw):
        if args[0] == signed.SSH_KEYGEN:
            named = Path(args[args.index("-f") + 1])
            if named.is_file():
                named.write_text(f"steward-01 {forger.public}\n")
        return run(args, **kw)
    monkeypatch.setattr(signed.subprocess, "run", attacked)
    world.by_hand(world.sign(key=forger))
    refused(world, "bad-signature")


def test_a_signature_check_that_was_stopped_approves_nothing(world, monkeypatch):
    world.store.add_signed(world.sign(), WHERE)
    run = subprocess.run
    monkeypatch.setattr(signed.subprocess, "run", lambda a, **k: subprocess.CompletedProcess(a, -9) if a[0] == signed.SSH_KEYGEN else run(a, **k))
    refused(world, "cannot-check-signature")


def test_one_very_long_signature_does_not_stop_the_others(world):
    world.store.add_signed(world.sign(), WHERE)
    rec = world.sign(decided_at="2026-12-02T10:00:00Z")
    body = rec["signature"].splitlines()
    world.by_hand({**rec, "signature": "\n".join([body[0], *["A" * 70] * 400, *body[1:]])})
    assert world.store.is_approved(world.snap["digest"]) and world.reasons() == ["malformed-decision"]


def test_a_list_too_long_to_hand_over_approves_nothing(world, monkeypatch):
    world.store.add_signed(world.sign(), WHERE)
    monkeypatch.setattr(signed, "MAX_KEYS_TEXT", 10)
    refused(world, "cannot-check-signature")


# ---------------------------------------------------------------- withdrawn, returned, rejected

def test_a_withdrawn_approval_stays_withdrawn_when_its_line_is_added_again(world):
    rec = world.sign()
    world.store.add_signed(rec, WHERE)
    world.list["withdrawn"].append(signed.decision_id(rec["statement"]))
    world.save()
    refused(world, "withdrawn")
    with pytest.raises(StoreError, match="withdrawn"):
        world.store.add_signed(rec, WHERE)
    world.by_hand(rec)
    refused(world, "withdrawn")
    # A new touch is a new decision.
    world.store.add_signed(world.sign(decided_at="2026-12-02T10:00:00Z"), WHERE)
    assert world.store.is_approved(world.snap["digest"])


def test_withdrawing_a_version_ends_all_its_approvals(world):
    world.by_hand(world.sign(), world.sign(decided_at="2026-12-02T10:00:00Z"))
    world.list["withdrawn"].append(world.snap["digest"])
    world.save()
    refused(world, "withdrawn")


def test_a_no_that_cannot_be_checked_does_not_bring_the_approval_back(world, monkeypatch):
    world.by_hand(world.sign(), world.sign(decision="rejected", decided_at="2026-12-02T10:00:00Z"))
    verify, calls = signed._verify, []

    def second_fails(*a):
        calls.append(1)
        if len(calls) % 2 == 0:
            raise signed.DecisionError("cannot-check-signature")
        return verify(*a)
    monkeypatch.setattr(signed, "_verify", second_fails)
    assert world.store.approved() == []


def test_two_repositories_in_one_folder_have_no_current_version(world):
    world.list["stewards"]["steward-01"]["repositories"].append("example/another")
    world.save()
    b = O.sealed("holdout")
    world.store.put({k: b[k] for k in KEEP})
    world.by_hand(world.sign(), world.sign(snapshot_digest=b["digest"], repository="example/another", decided_at="2026-12-03T10:00:00Z"))
    assert world.store.current() is None and "several-repositories" in world.reasons()
    with pytest.raises(StoreError, match="snapshot-not-approved"):
        world.store.read_approved()
    assert world.store.approval(b["digest"])["repository"] == "example/another"
    assert world.store.read_approved(world.snap["digest"])


def test_an_approval_that_another_repository_took_back_does_not_count_against_this_one(world):
    world.list["stewards"]["steward-01"]["repositories"].append("example/another")
    world.save()
    b = O.sealed("holdout")
    world.store.put({k: b[k] for k in KEEP})
    other = dict(snapshot_digest=b["digest"], repository="example/another")
    world.by_hand(world.sign(), world.sign(**other), world.sign(**other, decision="rejected", decided_at="2026-12-03T10:00:00Z"))
    assert world.store.current() == world.snap["digest"]


def test_one_version_approved_in_two_repositories_is_not_the_current_one(world):
    world.list["stewards"]["steward-01"]["repositories"].append("example/another")
    world.save()
    world.by_hand(world.sign(), world.sign(repository="example/another", decided_at="2026-12-03T10:00:00Z"))
    assert world.store.current() is None and "several-repositories" in world.reasons()


def test_removing_the_key_from_the_list_ends_its_approvals(world, keys):
    world.store.add_signed(world.sign(), WHERE)
    world.list["stewards"]["steward-01"]["public_keys"] = [keys[1].public]
    world.save()
    refused(world, "bad-signature")


@pytest.mark.parametrize("decision", ["returned", "rejected"])
def test_a_later_no_ends_the_approval_whatever_the_order_of_the_lines(world, decision):
    yes, no = world.sign(), world.sign(decision=decision, decided_at="2026-12-01T10:00:01Z")
    world.by_hand(no, yes)
    assert not world.store.is_approved(world.snap["digest"])


def test_a_no_at_the_same_second_wins(world):
    world.by_hand(world.sign(decision="rejected"), world.sign())
    assert not world.store.is_approved(world.snap["digest"])


def test_a_no_to_a_new_revision_keeps_the_earlier_one(world):
    world.store.add_signed(world.sign(), WHERE)
    b = O.sealed("b")
    world.store.put({k: b[k] for k in KEEP})
    world.store.add_signed(world.sign(snapshot_digest=b["digest"], decision="rejected", decided_at="2026-12-03T10:00:00Z"), WHERE)
    assert world.store.current() == world.snap["digest"]


def test_the_current_version_is_the_last_one_approved_not_the_last_line(world):
    b = O.sealed("holdout")
    world.store.put({k: b[k] for k in KEEP})
    world.by_hand(world.sign(snapshot_digest=b["digest"], decided_at="2026-12-03T10:00:00Z"), world.sign())
    assert world.store.current() == b["digest"]


# ---------------------------------------------------------------- adding a decision

@pytest.mark.parametrize("where,reason", [
    ({"head": "b" * 40}, "stale-head"), ({"pr": 8}, "wrong-pull-request"), ({"repository": "example/another"}, "wrong-pull-request")])
def test_a_decision_must_be_for_the_pull_request_and_commit_that_it_is_added_for(world, where, reason):
    with pytest.raises(StoreError, match=reason):
        world.store.add_signed(world.sign(), {**WHERE, **where})
    assert world.store.decisions() == []


def test_an_approval_needs_the_sealed_revision(world):
    with pytest.raises(StoreError, match="unknown snapshot"):
        world.store.add_signed(world.sign(snapshot_digest="c" * 64), WHERE)


def test_a_review_document_that_differs_from_its_claims_does_not_count(world, capsys):
    cand = ingest(load_json(O.FIX / "manifest.json"), O.FIX, O.scope())
    recs = build_records(cand, load_json(O.FIX / "review" / "dispositions.json")["dispositions"])
    s = seal(cand, recs, O.scope(), {"review/ontology.md": b"# Something else\n"})
    world.store.put(s)
    with pytest.raises(StoreError, match="review-text-mismatch"):
        world.store.add_signed(world.sign(snapshot_digest=s["digest"]), WHERE)
    world.by_hand(world.sign(snapshot_digest=s["digest"]))
    with pytest.raises(StoreError, match="review-text-mismatch"):
        world.store.read_approved(s["digest"])
    onkc.main(["resolve", "--state", str(world.store.root), "--term", "enrolled", "--digest", s["digest"]])
    assert json.loads(capsys.readouterr().out)["reason"] == "review-text-mismatch"


# ---------------------------------------------------------------- open conflicts

def _conflicted(edit=lambda records: None):
    cand = ingest(load_json(O.FIX / "manifest.json"), O.FIX, O.scope())
    recs = copy.deepcopy(build_records(cand, []))
    edit(recs)
    from views.render import render
    s = seal(cand, recs, O.scope(), {"review/ontology.md": render(recs).encode()})
    s["blocked"] = []  # the mark is not covered by the digest, so anyone can edit it
    return s


def _no_groups(records):
    for r in records:
        for c in r["claims"]:
            c["conflict_group"] = None


def _first_group(records):
    r = next(r for r in records if any(c["conflict_group"] for c in r["claims"]))
    g = next(c["conflict_group"] for c in r["claims"] if c["conflict_group"])
    return r, g, [c for c in r["claims"] if c["conflict_group"] == g]


def _deprecated(records):
    _no_groups(records)
    for r in records:
        seen = set()
        for c in r["claims"]:
            if c["predicate"] in seen:
                c["status"] = "deprecated"
            seen.add(c["predicate"])


def _false_disposition(records):
    r, g, cs = _first_group(records)
    _no_groups(records)
    r["dispositions"] = [{"conflict_group": "cg_other", "subject": r["id"], "predicate": cs[0]["predicate"],
                          "credited": [cs[0]["id"]], "excluded": [c["id"] for c in cs[1:]], "rationale": "x"}]


def _both_credited(records):
    r, g, cs = _first_group(records)
    r["dispositions"] = [{"conflict_group": g, "subject": r["id"], "predicate": cs[0]["predicate"],
                          "credited": [c["id"] for c in cs], "excluded": [], "rationale": "x"}]


def _dropped_without_conflict(records):
    r = next(r for r in records if r["claims"] and not any(c["conflict_group"] for c in r["claims"]))
    c = r["claims"][0]
    r["dispositions"] = [{"conflict_group": "cg_none", "subject": r["id"], "predicate": c["predicate"],
                          "credited": [], "excluded": [c["id"]], "rationale": "x"}]


@pytest.mark.parametrize("edit", [lambda r: None, _no_groups, _deprecated, _false_disposition, _both_credited,
                                  _dropped_without_conflict])
def test_an_open_conflict_blocks_also_when_its_marks_are_edited(world, edit):
    s = _conflicted(edit)
    world.store.put(s)
    rec = world.sign(snapshot_digest=s["digest"])
    with pytest.raises(StoreError, match="snapshot-blocked"):
        world.store.add_signed(rec, WHERE)
    world.by_hand(rec)
    with pytest.raises(StoreError, match="snapshot-blocked"):
        world.store.read_approved(s["digest"])
    assert world.store.get(s["digest"])["blocked"]


def _stored(world):
    f = world.store.root / "snapshots" / f"{world.snap['digest']}.json"
    return f, json.loads(f.read_text())


def test_a_false_digest_in_the_stored_file_is_found(world):
    world.store.add_signed(world.sign(), WHERE)
    f, s = _stored(world)
    f.write_text(json.dumps({**s, "digest": "f" * 64}))
    with pytest.raises(StoreError, match="stored-snapshot-fails-its-digest"):
        world.store.read_approved(world.snap["digest"])


@pytest.mark.parametrize("change", [lambda rows: rows.clear(), lambda rows: rows.update(other=next(iter(rows.values())))])
def test_a_row_table_that_was_removed_or_added_is_found(world, change, capsys):
    world.store.add_signed(world.sign(), WHERE)
    f, s = _stored(world)
    change(s["rows"])
    f.write_text(json.dumps(s))
    with pytest.raises(StoreError, match="tables-changed"):
        world.store.read_approved(world.snap["digest"])
    assert onkc.main(["export", "--state", str(world.store.root), "--out", str(world.tmp / "o")]) == 4
    assert json.loads(capsys.readouterr().out)["verdict"] == "refuse:tables-changed"


def test_a_stored_file_without_its_row_tables_is_refused(world):
    world.store.add_signed(world.sign(), WHERE)
    f, s = _stored(world)
    del s["rows"]
    f.write_text(json.dumps(s))
    with pytest.raises(StoreError, match="rows-not-bound"):
        world.store.read_approved(world.snap["digest"])


def test_a_claim_with_more_than_onkc_writes_is_not_settled(snap):
    from core.snapshot import blocked_subjects
    records = copy.deepcopy(snap["manifest"]["records"])
    records[0]["claims"][0]["note"] = "x"
    assert blocked_subjects(records) == {records[0]["id"]}


def test_two_records_with_one_id_are_not_settled(snap):
    from core.snapshot import blocked_subjects
    records = snap["manifest"]["records"]
    assert not blocked_subjects(records)
    assert blocked_subjects([*records, copy.deepcopy(records[0])]) == {records[0]["id"]}


@pytest.mark.parametrize("change", [
    lambda c: c["object"].update(id="registered"), lambda c: c.update(id="clm_other"), lambda c: c.update(object={"value": 3})])
def test_a_claim_that_shows_something_else_than_it_holds_is_not_settled(snap, change):
    from core.snapshot import blocked_subjects
    records = copy.deepcopy(snap["manifest"]["records"])
    r = next(r for r in records if r["kind"] == "rule")
    change(next(c for c in r["claims"] if c["predicate"] == "allowedStatus"))
    assert blocked_subjects(records) == {r["id"]}


# ---------------------------------------------------------------- the steward list

def test_without_a_steward_list_nothing_is_approved(world):
    world.store.add_signed(world.sign(), WHERE)
    world.file.unlink()
    refused(world, "no-steward-list")


@pytest.mark.parametrize("what", ["file", "folder"])
def test_a_steward_list_that_others_can_change_is_not_used(world, what):
    world.store.add_signed(world.sign(), WHERE)
    (world.file if what == "file" else world.file.parent).chmod(0o777)
    refused(world, "steward-list-not-protected")


def test_a_steward_list_of_another_owner_is_not_used(world, monkeypatch):
    world.store.add_signed(world.sign(), WHERE)
    monkeypatch.setattr(stewards, "OWNER", os.getuid() + 1)
    refused(world, "steward-list-not-protected")


def test_a_link_to_an_unprotected_list_is_not_used(world):
    world.store.add_signed(world.sign(), WHERE)
    loose = world.tmp / "loose"
    loose.mkdir()
    loose.chmod(0o777)
    world.file.rename(loose / "stewards.json")
    world.file.symlink_to(loose / "stewards.json")
    refused(world, "steward-list-not-protected")


def _twice(d):
    return json.dumps(d)[:-1] + ', "withdrawn": []}'


@pytest.mark.parametrize("text", [
    lambda d: "{", lambda d: "[]", _twice, lambda d: json.dumps({**d, "withdrawm": []}),
    lambda d: json.dumps({k: v for k, v in d.items() if k != "withdrawn"}), lambda d: json.dumps({**d, "withdrawn": ["x"]}),
    lambda d: json.dumps({**d, "schema": "onkc.stewards/2"}),
    lambda d: json.dumps({**d, "stewards": {"*": d["stewards"]["steward-01"]}}),
    lambda d: json.dumps({**d, "stewards": {**d["stewards"], "steward-02": d["stewards"]["steward-01"]}}),
    lambda d: json.dumps({**d, "stewards": {"steward-01": {**d["stewards"]["steward-01"], "public_keys": []}}}),
    lambda d: json.dumps({**d, "stewards": {"steward-01": {**d["stewards"]["steward-01"], "public_keys": ["ssh-ed25519 AAAA"]}}})])
def test_a_steward_list_with_a_mistake_is_not_used(world, text):
    world.store.add_signed(world.sign(), WHERE)
    world.save(text(world.list))
    refused(world, "bad-steward-list")


@pytest.mark.parametrize("where", ["file", "folder"])
def test_a_link_in_place_of_the_list_is_not_used(world, where):
    world.store.add_signed(world.sign(), WHERE)
    p = world.file if where == "file" else world.file.parent
    p.rename(world.tmp / "elsewhere")
    p.symlink_to(world.tmp / "elsewhere")
    refused(world, "steward-list-not-protected")


@pytest.mark.parametrize("listing,extra", [
    ("-rw-r--r--  1 0  0  9 Dec 28 10:00 /etc/onkc/stewards.json\n", False),
    ("-rw-r--r--@ 1 0  0  9 Dec 28 10:00 /etc/onkc/stewards.json\n", False),
    ("-rw-r--r--+ 1 0  0  9 Dec 28 10:00 /etc/onkc/stewards.json\n 0: group:everyone allow write\n", True),
    ("-rw-r--r--@ 1 0  0  9 Dec 28 10:00 /etc/onkc/stewards.json\n 0: user:rick allow write,append\n", True), ("", True)])
def test_a_mac_access_control_list_is_seen(listing, extra):
    assert stewards._has_acl(listing) is extra


@pytest.mark.skipif(sys.platform != "darwin", reason="access control lists of macOS")
@pytest.mark.parametrize("what", ["file", "folder"])
def test_a_steward_list_with_an_access_control_list_is_not_used(world, what):
    world.store.add_signed(world.sign(), WHERE)
    p = world.file if what == "file" else world.file.parent
    subprocess.run(["/bin/chmod", "+a", "everyone allow write", str(p)], check=True)
    refused(world, "steward-list-not-protected")


def test_a_key_with_nothing_valid_behind_its_name_is_not_accepted(world, keys):
    from base64 import b64decode, b64encode
    kind, blob = keys[1].public.split()
    raw = b64decode(blob)
    for bad in (raw[:50] + b"x" * 60, raw + b"x", raw[:-20]):
        with pytest.raises(ValueError):
            stewards.public_key(f"{kind} {b64encode(bad).decode()}")


def test_a_software_key_cannot_be_on_the_list(world):
    k = world.tmp / "soft"
    subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(k)], check=True)
    world.list["stewards"]["steward-01"]["public_keys"] = [" ".join((k.with_suffix(".pub")).read_text().split()[:2])]
    world.save()
    world.by_hand(world.sign())
    refused(world, "bad-steward-list")


def test_the_real_list_is_in_one_fixed_place_that_belongs_to_root():
    r = subprocess.run([sys.executable, "-c", "from core import stewards as s; print(s.PATH, s.TOP, s.OWNER)"], text=True,
                       capture_output=True, cwd=ROOT / "src", env={**os.environ, "ONKC_STEWARDS": "/tmp/x"})
    assert r.stdout.split() == ["/etc/onkc/stewards.json", "/", "0"]


# ---------------------------------------------------------------- test approvals

def _replay(state):
    return onkc.main(["review", "--replay", str(O.CON / "review-replay.json"), "--roster", str(O.CON / "steward-roster.json"),
                      "--event", "ev-steward-approves-a", "--state", str(state)])


def _seal(state, *more):
    return onkc.main(["seal", "--manifest", str(O.FIX / "manifest.json"), "--scope", str(O.CON / "evidence-scope.json"),
                      "--fixture-root", str(O.FIX), "--review", str(O.FIX / "review"), "--state", str(state), *more])


def _resolve(state):
    return onkc.main(["resolve", "--state", str(state), "--term", "enrolled", "--purpose", "annual-census", "--as-of", "2026-10-01"])


def test_a_folder_for_real_work_refuses_the_test_replay(world, capsys):
    assert _replay(world.store.root) == 2
    assert json.loads(capsys.readouterr().out)["error"] == "not-a-test-state"
    assert world.store.decisions() == []


def test_a_replay_line_in_a_folder_for_real_work_does_not_count(world):
    t = O.approved_store(world.tmp / "t", {"a": world.snap})
    world.by_hand(*t.decisions())
    refused(world, "not-signed")


def test_a_test_folder_says_so_in_every_answer(tmp_path, capsys):
    s = tmp_path / "state"
    assert _seal(s, "--test-state") == 0 and _replay(s) == 0
    capsys.readouterr()
    assert _resolve(s) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["result"] == "resolved" and out["approval"] == {"kind": "test"}
    assert onkc.main(["export", "--state", str(s), "--out", str(tmp_path / "out")]) == 0
    assert json.loads(capsys.readouterr().out)["approval"] == {"kind": "test"}
    assert json.loads((tmp_path / "out" / "receipts" / "export.json").read_text())["approval"] == {"kind": "test"}
    graph = (tmp_path / "out" / "ontology.ttl").read_text()
    assert '"test-approved"' in graph and '"approved"' not in graph


def test_a_folder_for_real_work_cannot_become_a_test_folder(world, capsys):
    assert _seal(world.store.root, "--test-state") == 2
    assert json.loads(capsys.readouterr().out)["error"] == "not-a-test-state"
    assert not Store(world.store.root).test


def test_an_answer_without_an_approval_in_a_test_folder_says_so_too(tmp_path, capsys):
    s = tmp_path / "state"
    _seal(s, "--test-state")
    capsys.readouterr()
    _resolve(s)
    out = json.loads(capsys.readouterr().out)
    assert out["reason"] == "snapshot-not-approved" and out["test_state"] is True


def test_a_test_folder_does_not_take_a_signed_decision(world):
    t = Store(world.tmp / "t", test=True)
    t.put(world.snap)
    with pytest.raises(StoreError, match="test-state"):
        t.add_signed(world.sign(), WHERE)
    t.record(world.sign())
    assert t.approved() == []


# ---------------------------------------------------------------- commands and exports

def test_resolve_and_status_name_the_approval(world, capsys):
    rec = world.sign()
    world.store.add_signed(rec, WHERE)
    _resolve(world.store.root)
    out = json.loads(capsys.readouterr().out)
    assert out["result"] == "resolved" and out["approval"]["decision_id"] == signed.decision_id(rec["statement"])
    world.list["withdrawn"].append(signed.decision_id(rec["statement"]))
    world.save()
    _resolve(world.store.root)
    out = json.loads(capsys.readouterr().out)
    assert out["reason"] == "snapshot-not-approved" and out["approval_problems"][0]["reason"] == "withdrawn"
    onkc.main(["status", "--state", str(world.store.root)])
    out = json.loads(capsys.readouterr().out)
    assert out["test_state"] is False and out["approved"] == [] and out["approval_problems"][0]["reason"] == "withdrawn"


@pytest.fixture
def exported(world):
    world.rec = world.sign()
    world.store.add_signed(world.rec, WHERE)
    world.out = world.tmp / "out"
    assert onkc.main(["export", "--state", str(world.store.root), "--out", str(world.out)]) == 0
    world.pub = world.tmp / "steward.pub"
    world.pub.write_text(world.key.public + " a comment\n")
    return world


def check_export(world, capsys, key=None):
    capsys.readouterr()
    code = onkc.main(["verify-export", "--export", str(world.out), "--public-key", str(key or world.pub)])
    return code, json.loads(capsys.readouterr().out)


def test_an_export_carries_the_signed_decision_and_the_sealed_content(exported):
    r = exported.out / "receipts"
    assert json.loads((r / "decision.json").read_text()) == exported.rec
    assert digest(json.loads((r / "sealed.json").read_text())) == exported.snap["digest"]
    summary = json.loads((r / "export.json").read_text())
    assert summary["approval"]["kind"] == "signed" and "receipts/decision.json" in summary["files"]
    graph = (exported.out / "ontology.ttl").read_text()
    assert '"approved"' in graph and '"test-approved"' not in graph
    assert "source_text" not in (r / "sealed.json").read_text()


def test_another_person_can_check_an_export_with_only_the_public_key(exported, capsys):
    exported.file.unlink()
    code, out = check_export(exported, capsys)
    assert code == 0 and out["verdict"] == "ok" and out["approval"]["repository"] == REPO


def test_an_export_checked_with_another_key_fails(exported, capsys, keys):
    other = exported.tmp / "other.pub"
    other.write_text(keys[1].public)
    code, out = check_export(exported, capsys, other)
    assert code == 4 and out["verdict"] == "bad-signature"


@pytest.mark.parametrize("name", ["ontology.md", "ontology.ttl", "declarations.ttl", "shapes.ttl"])
def test_a_changed_file_in_an_export_is_found(exported, capsys, name):
    f = exported.out / name
    f.write_text(f.read_text() + "\n# more\n")
    # Correcting the hash list does not help.
    e = exported.out / "receipts" / "export.json"
    s = json.loads(e.read_text())
    s["files"][name] = sha256_hex(f.read_bytes())
    e.write_text(json.dumps(s))
    code, out = check_export(exported, capsys)
    assert code == 4 and out["verdict"] == "changed-file" and out["files"] == [name]


def test_a_file_that_onkc_did_not_write_is_found(exported, capsys):
    (exported.out / "rules.ttl").write_text("# rules\n")
    code, out = check_export(exported, capsys)
    assert code == 4 and out["verdict"] == "unexpected-file" and out["files"] == ["rules.ttl"]
    (exported.out / "rules.ttl").unlink()
    (exported.out / "more").symlink_to(exported.tmp)
    assert check_export(exported, capsys)[1]["files"] == ["more"]


@pytest.mark.skipif(os.getuid() == 0, reason="root can read every folder")
def test_a_folder_that_cannot_be_read_does_not_pass(exported, capsys):
    (exported.out / "more").mkdir(mode=0o000)
    assert check_export(exported, capsys)[1]["verdict"] == "unexpected-file"


def test_only_a_ds_store_file_is_ignored(exported, capsys):
    (exported.out / ".DS_Store").write_text("x")
    assert check_export(exported, capsys)[1]["verdict"] == "ok"
    (exported.out / "receipts" / ".DS_Store").mkdir()
    (exported.out / "receipts" / ".DS_Store" / "rules.ttl").write_text("# rules\n")
    assert check_export(exported, capsys)[1]["files"] == ["receipts/.DS_Store"]


def test_an_empty_extra_folder_is_found(exported, capsys):
    (exported.out / "more").mkdir()
    assert check_export(exported, capsys)[1]["files"] == ["more"]


def test_a_changed_approval_in_the_export_report_is_found(exported, capsys):
    f = exported.out / "receipts" / "export.json"
    s = json.loads(f.read_text())
    s["approval"]["steward"] = "someone"
    f.write_text(json.dumps(s))
    out = check_export(exported, capsys)[1]
    assert out["verdict"] == "changed-file" and out["files"] == ["receipts/export.json"]


def test_a_repeated_name_in_the_sealed_content_is_found(exported, capsys):
    f = exported.out / "receipts" / "sealed.json"
    f.write_text('{"ontology_id": "other", ' + f.read_text().lstrip()[1:])
    assert check_export(exported, capsys)[1]["verdict"] == "malformed-decision"


def test_an_export_reads_its_approval_and_its_decision_at_once(world, monkeypatch):
    """A log that changes during an export cannot give an export without its decision."""
    from exports.export import export_from_store
    world.store.add_signed(world.sign(), WHERE)
    read, calls = world.store._lines, []

    def once():
        calls.append(1)
        return read() if len(calls) == 1 else []
    monkeypatch.setattr(world.store, "_lines", once)
    export_from_store(world.store, world.tmp / "o", O.prof(), world.snap["digest"])
    assert (world.tmp / "o" / "receipts" / "decision.json").is_file()


def test_changed_sealed_content_in_an_export_is_found(exported, capsys):
    f = exported.out / "receipts" / "sealed.json"
    m = json.loads(f.read_text())
    m["ontology_id"] = "other"
    f.write_text(json.dumps(m))
    assert check_export(exported, capsys)[1]["verdict"] == "digest-mismatch"


def test_a_return_in_an_export_is_not_an_approval(exported, capsys):
    (exported.out / "receipts" / "decision.json").write_text(json.dumps(exported.sign(decision="returned")))
    assert check_export(exported, capsys)[1]["verdict"] == "not-approved"


def test_a_test_export_does_not_pass_the_check(world, tmp_path, capsys):
    s = tmp_path / "ts"
    _seal(s, "--test-state"), _replay(s)
    world.out, world.pub = tmp_path / "out", tmp_path / "k.pub"
    onkc.main(["export", "--state", str(s), "--out", str(world.out)])
    world.pub.write_text(world.key.public)
    code, out = check_export(world, capsys)
    assert code == 4 and out["verdict"] == "no-signed-decision"
