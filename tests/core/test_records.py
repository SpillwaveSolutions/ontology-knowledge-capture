"""Approval by an accepted record in Git, and the ways in which Touch ID stays required (F-001, F-005, F-007, ticket 34)."""
import functools
import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "tests")]

import onkc  # noqa: E402
from conformance import outputs as O  # noqa: E402
from core import records, signed, stewards  # noqa: E402
from core.store import Store  # noqa: E402
from software_key import SoftwareKey  # noqa: E402

KEEP = ("envelope", "digest", "manifest", "blocked", "rows")
ASK = ("--term", "enrolled", "--purpose", "advising-outreach", "--as-of", "2026-10-01")


@pytest.fixture(scope="module")
def snaps():
    return {x: {k: s[k] for k in KEEP} for x in "ab" for s in [O.sealed(x)]}


@pytest.fixture(scope="module")
def key(tmp_path_factory):
    """Made on first use, because it needs openssl."""
    return functools.cache(lambda: SoftwareKey(tmp_path_factory.mktemp("keys"), "steward"))


class World:
    def __init__(self, tmp, key, snaps, capsys):
        self.tmp, self._key, self.capsys = tmp, key, capsys
        self.repo = tmp / "project"
        self.repo.mkdir()
        self.git("init", "-q")
        self.state = self.repo / ".onkc"
        self.a, self.b = snaps["a"], snaps["b"]
        self.da, self.db = self.a["digest"], self.b["digest"]
        self.store.put(self.a)
        self.list = tmp / "etc" / "stewards.json"

    @property
    def key(self):
        return self._key()

    @property
    def store(self):
        return Store(self.state)

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=Ada", "-c", "user.email=ada@example.org", *args], cwd=self.repo, check=True,
                              capture_output=True, text=True).stdout.strip()

    def commit(self, *paths):
        self.git("add", "-A", "--", *(paths or ("onkc",)))
        self.git("commit", "-q", "-m", "decision")

    def run(self, command, *args, state=None):
        code = onkc.main([command, "--state", str(state or self.state), *args])
        return code, json.loads(self.capsys.readouterr().out)

    def record(self, d=None, status="accepted", commit=True, when=None):
        code, out = self.run("record", "--digest", d or self.da, "--status", status, "--steward", "Ada: the \"steward\"")
        assert code == 0, out
        if when:
            self.edit(d or self.da, decided_at=when)
        if commit:
            self.commit()
        return Path(out["record"])

    def record_by_hand(self, status, d=None):
        """`onkc record` refuses this where Touch ID is required."""
        snap = self.store.get(d or self.da)
        records.Project(self.repo).write({
            "type": records.TYPE, "schema": records.SCHEMA, "status": status, "ontology_id": snap["manifest"]["ontology_id"],
            "snapshot_digest": snap["digest"], "tables_digest": signed.tables_digest(snap), "steward": "Ada", "decided_at": records.now()})
        self.commit()

    def file(self, d=None):
        return self.repo / records.FOLDER / f"{d or self.da}.md"

    def edit(self, d=None, **fields):
        f = self.file(d)
        f.write_text("\n".join(next((f"{k}: {v}" for k, v in fields.items() if x.startswith(f"{k}:")), x) for x in f.read_text().split("\n")))

    def resolve(self, *args):
        return self.run("resolve", *ASK, *args)[1]

    def export(self, *args):
        return self.run("export", "--out", str(self.tmp / "out"), *args)

    def reasons(self, *args):
        """Nothing is approved. Why?"""
        out = self.resolve(*args)
        assert out["reason"] == "snapshot-not-approved" and "approval" not in out, out
        code, no = self.export(*args)
        assert code == 4 and no["verdict"] == "refuse:not-approved" and not (self.tmp / "out").exists()
        assert no["approval_problems"] == out["approval_problems"]
        return [p["reason"] for p in out["approval_problems"]]

    def steward_list(self, **more):
        self.list.parent.mkdir(mode=0o755, exist_ok=True)
        self.list.write_text(json.dumps({"schema": "onkc.stewards/1", "withdrawn": [], "stewards": {
            "steward-01": {"public_keys": [self.key.public], "repositories": ["example/ontology"]}}, **more}))
        self.list.chmod(0o644)

    def sign(self, d=None):
        snap = self.store.get(d or self.da)
        st = signed.statement(repository="example/ontology", pr=7, head="a" * 40, author="someone", snapshot_digest=snap["digest"],
                              tables_digest=signed.tables_digest(snap), decision="approved", steward="steward-01",
                              decided_at="2026-12-01T10:00:00Z")
        self.store.add_signed(signed.record(st, self.key.sign(signed.statement_bytes(st), signed.NAMESPACE, 1)),
                              {"repository": "example/ontology", "pr": 7, "head": "a" * 40})

    def policy(self, text=None):
        f = self.repo / records.POLICY
        f.parent.mkdir(exist_ok=True)
        f.write_text(json.dumps(records.POLICY_CONTENT) if text is None else text)
        self.commit()
        return f


@pytest.fixture
def world(tmp_path, key, snaps, monkeypatch, capsys):
    monkeypatch.setattr(stewards, "PATH", tmp_path / "etc" / "stewards.json")
    monkeypatch.setattr(stewards, "TOP", tmp_path)
    monkeypatch.setattr(stewards, "OWNER", os.getuid())
    return World(tmp_path, key, snaps, capsys)


# ---------------------------------------------------------------- an accepted record

def test_an_accepted_record_approves_the_version(world):
    assert world.reasons() == ["no-approval-record"]
    world.record()
    out = world.resolve()
    assert out["result"] == "resolved" and out["approval"]["kind"] == "record"
    assert out["approval"]["steward"] == 'Ada: the "steward"' and out["approval"]["author"] == "Ada"
    assert out["approval"]["commit"] == world.git("rev-parse", "HEAD") and out["approval"]["record"] == f"onkc/approvals/{world.da}.md"
    assert world.resolve("--digest", world.da)["approval"] == out["approval"]
    code, done = world.export()
    assert code == 0 and done["approval"] == out["approval"]
    assert '"approved"' in (world.tmp / "out/ontology.ttl").read_text()
    status = world.run("status")[1]
    assert status["approvals"] == {world.da: out["approval"]} and status["current"] == world.da and status["approval_problems"] == []


def test_a_record_counts_only_after_a_commit(world):
    f = world.record(commit=False)
    assert world.reasons() == ["record-not-committed"]
    world.commit()
    assert world.resolve()["result"] == "resolved"
    f.write_text(f.read_text().replace("accepted", "withdrawn"))
    assert world.reasons() == ["record-not-committed"]
    f.unlink()
    assert world.reasons() == ["record-not-committed"]


def test_other_line_endings_in_the_working_copy_are_fine(world):
    f = world.record()
    f.write_bytes(f.read_bytes().replace(b"\n", b"\r\n"))
    assert world.resolve()["result"] == "resolved"


@pytest.mark.parametrize("status", ["returned", "rejected", "withdrawn"])
def test_another_status_approves_nothing_and_says_so(world, status):
    world.record(status=status)
    assert world.reasons() == [f"status-{status}"]


@pytest.mark.parametrize("fields,reason", [
    ({"status": "Accepted"}, "unknown-status"), ({"status": "approved"}, "unknown-status"), ({"status": ""}, "malformed-record"),
    ({"snapshot_digest": "b" * 64}, "record-for-another-version"), ({"snapshot_digest": "b" * 12}, "malformed-record"),
    ({"steward": ""}, "malformed-record"), ({"decided_at": "2026-12-01"}, "malformed-record"), ({"decided_at": "2999-01-01T00:00:00Z"}, "decided-in-the-future"),
    ({"ontology_id": "another"}, "record-for-another-ontology"), ({"schema": "onkc.approval-record/2"}, "malformed-record"),
    ({"steward": "x\nstatus: accepted"}, "malformed-record")])
def test_a_record_that_does_not_fit_approves_nothing_and_says_why(world, fields, reason):
    world.record(commit=False)
    world.edit(**fields)
    world.commit()
    assert world.reasons() == [reason]


def test_a_record_for_another_table_is_refused(world):
    world.record(commit=False)
    world.edit(tables_digest="b" * 64)
    world.commit()
    out = world.resolve()
    assert out["reason"] == "tables-changed" and "approval" not in out
    assert world.export()[1]["verdict"] == "refuse:tables-changed"


def test_a_changed_version_needs_its_own_record(world):
    world.record()
    world.store.put(world.b)
    assert world.reasons("--digest", world.db) == ["no-record-for-this-version"]
    assert world.resolve()["result"] == "resolved"  # the accepted one stays in use
    shutil.copy(world.file(), world.file(world.db))
    world.commit()
    assert world.reasons("--digest", world.db) == ["record-for-another-version"]


def test_a_changed_source_claim_or_document_makes_an_unapproved_version(world):
    """The digest covers each of them, so the record of the old version does not fit."""
    world.record()
    for change in (lambda m: m["records"][0].update(id="other"), lambda m: m["pins"][0].update(revision="0" * 64),
                   lambda m: m["documents"][0].update(sha256="0" * 64)):
        m = json.loads(json.dumps(world.a["manifest"]))
        change(m)
        d = signed.digest(m)
        (world.state / "snapshots" / f"{d}.json").write_text(json.dumps(world.a | {"manifest": m, "digest": d}))
        assert world.reasons("--digest", d) == ["no-record-for-this-version"]


def test_a_later_commit_withdraws_an_acceptance(world):
    world.record()
    assert world.resolve()["result"] == "resolved"
    world.record(status="withdrawn")
    assert world.reasons() == ["status-withdrawn"]


def test_the_newest_accepted_version_is_the_current_one(world):
    world.store.put(world.b)
    world.record(when="2026-12-02T00:00:00Z")
    world.record(world.db, when="2026-12-01T00:00:00Z")
    assert world.store.current() == world.da and world.store.approved() == [world.db, world.da]
    world.record(status="withdrawn")
    assert world.store.current() == world.db


def test_an_older_version_does_not_pass_for_a_newer_one_that_is_not_here(world):
    world.record(when="2026-12-01T00:00:00Z")
    world.store.put(world.b)
    world.record(world.db, when="2026-12-02T00:00:00Z")
    (world.state / "snapshots" / f"{world.db}.json").unlink()
    assert world.reasons() == ["not-sealed-here"]
    assert world.resolve("--digest", world.da)["result"] == "resolved"


def test_two_versions_accepted_at_one_time_have_no_current_one(world):
    world.store.put(world.b)
    for d in (world.da, world.db):
        world.record(d, when="2026-12-01T00:00:00Z")
    assert world.reasons() == ["accepted-at-the-same-time"]


def test_two_ontologies_in_one_folder_have_no_current_version(world):
    other = json.loads(json.dumps(world.a))
    other["manifest"]["ontology_id"] = "another-ontology"
    other["digest"] = signed.digest(other["manifest"])
    world.store.put(other)
    world.record()
    world.record(other["digest"])
    assert world.reasons() == ["several-ontologies"]
    assert world.resolve("--digest", world.da)["result"] == "resolved"


def test_a_link_in_place_of_a_record_does_not_count(world):
    f = world.record()
    f.rename(world.repo / "real.md")
    f.symlink_to("../../real.md")
    world.commit("onkc", "real.md")
    assert world.reasons() == ["record-not-committed"]


def test_index_files_beside_the_records_are_not_records(world):
    world.record()
    (world.file().parent / "index.md").write_text("# Records\n")
    assert world.run("status")[1]["approval_problems"] == []


def test_a_state_folder_outside_the_project_needs_the_project(world):
    world.record()
    shutil.copytree(world.state, world.tmp / "elsewhere")
    code, out = world.run("resolve", *ASK, state=world.tmp / "elsewhere")
    assert [p["reason"] for p in out["approval_problems"]] == ["state-not-in-a-project"]
    assert world.run("resolve", *ASK, "--project", str(world.repo), state=world.tmp / "elsewhere")[1]["result"] == "resolved"


def test_a_line_in_the_log_does_not_approve(world):
    """ONKC 0.1.2 and earlier counted one."""
    world.store.record({"envelope": "onkc.decision/1", "outcome": "approved", "review_id": "r", "snapshot_digest": world.da})
    assert world.reasons() == ["not-signed"]
    world.record()
    assert world.resolve()["approval"]["kind"] == "record"


def test_a_record_does_not_count_in_a_test_folder(world, snaps):
    state = world.repo / "test-state"
    Store(state, test=True).put(snaps["a"])
    world.record()
    assert world.run("resolve", *ASK, state=state)[1]["reason"] == "snapshot-not-approved"
    code, out = world.run("record", "--digest", world.da, "--status", "accepted", "--steward", "Ada", state=state)
    assert (code, out["error"]) == (2, "test-state")


# ---------------------------------------------------------------- an older version does not pass for the current one

def two(world):
    world.store.put(world.b)
    world.record(when="2026-12-01T00:00:00Z")
    world.record(world.db, when="2026-12-02T00:00:00Z")
    assert world.resolve()["approved_digest"] == world.db
    return world.state / "snapshots" / f"{world.db}.json"


def _rows(snap):
    snap["rows"] = {}


def _content(snap):
    snap["manifest"]["records"].pop()


@pytest.mark.parametrize("change,reason,verdict", [
    (_rows, "tables-changed", "refuse:tables-changed"), (_content, "stored-snapshot-fails-its-digest", "refuse:not-approved"),
    (None, "stored-snapshot-not-readable", "refuse:not-approved")])
def test_a_newer_accepted_version_that_cannot_be_used_stops_the_answer(world, change, reason, verdict):
    f = two(world)
    snap = json.loads(f.read_text())
    if change:
        change(snap)
    f.write_text(json.dumps(snap) if change else "{")
    out = world.resolve()
    assert out["reason"] == reason and "approval" not in out and world.export()[1]["verdict"] == verdict
    status = world.run("status")[1]
    assert status["current"] is None and status["approved"] == [world.da] and [p["reason"] for p in status["approval_problems"]] == [reason]
    out = world.resolve("--digest", world.da)  # the healthy version still answers
    assert out["result"] == "resolved" and "approval_problems" not in out


@pytest.mark.parametrize("change,reason", [
    (lambda w: w.record(w.db, status="withdrawn"), "status-withdrawn"), (lambda w: w.file(w.db).unlink(), "record-not-committed"),
    (lambda w: (w.edit(w.db, status="Accepted"), w.commit()), "unknown-status"), (lambda w: (w.edit(w.db, steward=""), w.commit()), "malformed-record")])
def test_an_answer_from_an_older_version_says_what_is_newer(world, change, reason):
    two(world)
    change(world)
    out = world.resolve()
    assert out["approved_digest"] == world.da and [p["reason"] for p in out["approval_problems"]] == [reason]
    done = world.export()[1]
    assert done["verdict"] == "ok" and done["approval_problems"] == out["approval_problems"]
    assert "approval_problems" not in json.loads((world.tmp / "out/receipts/export.json").read_text())


def test_an_answer_does_not_repeat_older_decisions(world):
    two(world)
    world.record(status="withdrawn")
    world.edit(decided_at="2026-12-01T00:00:00Z")
    world.commit()
    assert "approval_problems" not in world.resolve()


def test_an_answer_names_the_project_and_the_ontology_but_an_export_keeps_no_folder_name(world):
    world.record()
    approval = world.export()[1]["approval"]
    assert approval == world.resolve()["approval"]
    assert approval["project"] == str(world.repo.resolve()) and approval["ontology_id"] == world.a["manifest"]["ontology_id"]
    assert str(world.tmp) not in "".join(f.read_text() for f in (world.tmp / "out").rglob("*") if f.is_file())


def test_status_reads_everything_once(world, monkeypatch):
    two(world)
    calls, real = [], Store.approvals
    monkeypatch.setattr(Store, "approvals", lambda self: calls.append(1) or real(self))
    world.run("status")
    assert len(calls) == 1


# ---------------------------------------------------------------- writing a record

def test_a_record_is_not_written_for_a_version_that_is_not_ready(world):
    def stop(*args, d=world.da):
        code, out = world.run("record", "--digest", d, "--status", "accepted", *(args or ("--steward", "Ada")))
        assert code == 2 and not world.file(d).exists()
        return out["error"]
    assert stop(d="b" * 64) == "unknown-snapshot" and stop(d=world.da[:12]) == "invalid-digest"
    assert stop("--steward", " ") == stop("--steward", "a\nb") == "bad-steward-name"
    f = world.state / "snapshots" / f"{world.da}.json"
    snap = json.loads(f.read_text())
    snap["manifest"]["documents"][0]["sha256"] = "0" * 64
    snap["digest"] = signed.digest(snap["manifest"])
    f.with_name(f"{snap['digest']}.json").write_text(json.dumps(snap))
    assert stop(d=snap["digest"]) == "review-text-mismatch"


def test_a_record_is_not_written_through_a_link(world):
    (world.tmp / "other").mkdir()
    (world.repo / "onkc").symlink_to(world.tmp / "other")
    out = world.run("record", "--digest", world.da, "--status", "accepted", "--steward", "Ada")[1]
    assert out["error"] == "record-path-not-usable" and not any((world.tmp / "other").iterdir())


def test_a_temporary_file_that_is_a_link_is_not_followed(world):
    folder = world.file().parent
    folder.mkdir(parents=True)
    (folder / f"{world.da}.{os.getpid()}.tmp").symlink_to(world.tmp / "target")
    out = world.run("record", "--digest", world.da, "--status", "accepted", "--steward", "Ada")[1]
    assert out["error"] == "record-path-not-usable" and not (world.tmp / "target").exists() and not world.file().exists()


def test_a_mistyped_project_is_not_the_repository_above_it(world):
    world.record()
    assert world.reasons("--project", str(world.repo / "typo")) == ["project-not-found"]


def test_a_mistyped_state_folder_is_not_made(world):
    out = world.run("record", "--digest", world.da, "--status", "accepted", "--steward", "Ada", state=world.tmp / "typo")[1]
    assert out["error"] == "no-state-folder" and not (world.tmp / "typo").exists()


# ---------------------------------------------------------------- Touch ID stays required

def test_with_a_steward_list_a_record_alone_approves_nothing(world):
    world.record()
    world.steward_list()
    assert world.reasons() == ["touch-id-required"]
    assert world.run("record", "--digest", world.da, "--status", "accepted", "--steward", "Ada")[1]["error"] == "touch-id-required"
    world.sign()
    assert world.resolve()["approval"]["kind"] == "signed" and world.run("status")[1]["approvals"][world.da]["kind"] == "signed"


def test_the_list_can_say_that_a_record_is_enough_for_one_ontology(world):
    world.record()
    world.steward_list(record_is_enough=["another-ontology"])
    assert world.reasons() == ["touch-id-required"]
    world.steward_list(record_is_enough=[world.a["manifest"]["ontology_id"]])
    assert world.resolve()["approval"]["kind"] == "record"
    world.steward_list(record_is_enough=[world.a["manifest"]["ontology_id"]], withdrawn=[world.da])
    assert world.reasons() == ["withdrawn"]


@pytest.mark.parametrize("damage,reason", [
    (lambda w: w.list.unlink(), "no-steward-list"), (lambda w: w.list.chmod(0o666), "steward-list-not-protected"),
    (lambda w: w.list.write_text("{"), "bad-steward-list"), (lambda w: w.steward_list(record_is_enough="x"), "bad-steward-list"),
    (lambda w: (w.list.unlink(), w.list.symlink_to("gone")), "steward-list-not-protected")])
@pytest.mark.parametrize("was_signed", [False, True])
def test_a_lost_or_damaged_list_does_not_bring_the_record_back(world, damage, reason, was_signed):
    world.record()
    world.steward_list()
    if was_signed:
        world.sign()
    damage(world)
    assert reason in world.reasons()


def test_a_folder_that_this_user_may_not_open_is_not_a_missing_list(world, monkeypatch):
    world.record()
    real = os.lstat

    def lstat(p, **kw):
        if Path(p) == stewards.PATH:
            raise PermissionError(13, "no")
        return real(p, **kw)
    monkeypatch.setattr(os, "lstat", lstat)
    assert "steward-list-unreadable" in world.reasons()


@pytest.mark.parametrize("line", [None, "{broken"])
def test_signed_decisions_without_any_steward_folder_are_refused(world, line):
    """The state folder came from another computer (F-005). A damaged line could have been a signed one."""
    world.record()
    if line:
        world.store.log.write_text(line + "\n")
    else:
        world.steward_list()
        world.sign()
        shutil.rmtree(world.list.parent)
    assert "no-steward-list" in world.reasons()


def test_a_project_can_ask_for_touch_id_on_a_computer_without_a_list(world):
    world.record()
    f = world.policy()
    assert world.reasons() == ["touch-id-required", "no-steward-list"]
    f.unlink()  # not committed
    assert "touch-id-required" in world.reasons()
    world.policy("{}")
    assert world.reasons() == ["bad-approval-policy", "touch-id-required", "no-steward-list"]
    world.steward_list(record_is_enough=[world.a["manifest"]["ontology_id"]])
    assert "touch-id-required" in world.reasons()


def test_another_repository_does_not_hide_the_policy_of_the_project(world):
    world.policy()
    other = world.tmp / "other"
    for repo in (other, world.state):
        repo.mkdir(exist_ok=True)
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
        run = world.run("record", "--digest", world.da, "--status", "accepted", "--steward", "Ada", "--project", str(repo))[1]
        assert (run["error"], run["because"]) == ("touch-id-required", "approval-policy")
        assert "touch-id-required" in world.reasons("--project", str(repo))


def test_a_withdrawn_record_of_a_signed_version_is_named(world):
    world.steward_list()
    world.sign()
    world.record_by_hand(status="withdrawn")
    out = world.resolve()
    assert out["approval"]["kind"] == "signed" and [(p["record"], p["reason"]) for p in out["approval_problems"]] == [(f"onkc/approvals/{world.da}.md", "touch-id-required")]


def test_a_newer_accepted_record_without_a_signature_is_named(world):
    world.steward_list()
    world.sign()
    world.store.put(world.b)
    world.record_by_hand("accepted", world.db)
    out = world.resolve()
    assert out["approved_digest"] == world.da and [(p["record"], p["reason"]) for p in out["approval_problems"]] == [(f"onkc/approvals/{world.db}.md", "touch-id-required")]
    assert world.export()[1]["approval_problems"] == out["approval_problems"] == world.run("status")[1]["approval_problems"]


def test_status_and_resolve_agree_on_a_damaged_signed_version(world):
    world.steward_list()
    world.sign()
    (world.state / "snapshots" / f"{world.da}.json").write_text("{")
    status = world.run("status")[1]
    assert status["approved"] == [] and status["current"] is None and [p["reason"] for p in status["approval_problems"]] == ["stored-snapshot-not-readable"]
    assert world.resolve()["reason"] == "stored-snapshot-not-readable"


@pytest.mark.parametrize("damage", [lambda m: m.pop("ontology_id"), lambda m: m.pop("documents"), lambda m: m["documents"][0].pop("path")])
def test_a_stored_version_without_a_needed_part_does_not_stop_the_others(world, damage):
    world.record(when="2026-12-02T00:00:00Z")
    m = json.loads(json.dumps(world.a["manifest"]))
    damage(m)
    d = signed.digest(m)
    (world.state / "snapshots" / f"{d}.json").write_text(json.dumps(world.a | {"manifest": m, "digest": d}))
    shutil.copy(world.file(), world.file(d))
    world.edit(d, snapshot_digest=d, decided_at="2026-12-01T00:00:00Z")
    world.commit()
    assert world.resolve()["approved_digest"] == world.da and len(world.run("status")[1]["approval_problems"]) == 1


def test_an_empty_digest_is_not_a_request_for_the_current_version(world):
    world.record()
    assert world.reasons("--digest", "") == ["no-record-for-this-version"]


@pytest.mark.skipif(sys.platform != "linux", reason="Linux access lists")
def test_a_linux_access_list_that_lets_another_user_write_is_seen(world):
    """F-007: the kernel shows the mask of an access list in the group bits, so the mode check finds it."""
    world.steward_list()
    acl = struct.pack("<I", 2) + b"".join(struct.pack("<HHI", *e) for e in (
        (1, 6, 0xFFFFFFFF), (2, 6, 12345), (4, 4, 0xFFFFFFFF), (16, 6, 0xFFFFFFFF), (32, 4, 0xFFFFFFFF)))
    try:
        os.setxattr(world.list, "system.posix_acl_access", acl)
    except OSError:
        pytest.skip("this file system has no access lists")
    with pytest.raises(stewards.StewardError, match="steward-list-not-protected"):
        stewards.load()


# ---------------------------------------------------------------- an export with a record

def verify(world, *args):
    code = onkc.main(["verify-export", "--export", str(world.tmp / "out"), *args])
    return code, json.loads(world.capsys.readouterr().out)


def test_an_export_with_a_record_can_be_checked_without_a_key(world):
    world.record()
    world.export()
    code, out = verify(world)
    assert (code, out["verdict"], out["approval"]["kind"]) == (0, "ok", "record") and "cannot tell who wrote it" in out["note"]
    (world.tmp / "key.pub").write_text(world.key.public)
    assert verify(world, "--public-key", str(world.tmp / "key.pub"))[1]["verdict"] == "no-signed-decision"


@pytest.mark.parametrize("name,change,verdict", [
    ("ontology.ttl", lambda s: s + "\n", "changed-file"), ("receipts/approval-record.md", lambda s: s.replace("accepted", "returned", 1), "not-approved"),
    ("receipts/approval-record.md", lambda s: "", "malformed-record"), ("receipts/sealed.json", lambda s: s.replace("enrol", "other"), "record-for-another-version"),
    ("receipts/export.json", lambda s: s.replace('"record"', '"signed"', 1), "changed-file"), ("receipts/sealed.json", lambda s: "[]", "record-for-another-version"),
    ("receipts/export.json", lambda s: '{"approval": 1}', "changed-file")])
def test_a_changed_export_with_a_record_is_found(world, name, change, verdict):
    world.record()
    world.export()
    f = world.tmp / "out" / name
    f.write_text(change(f.read_text()))
    assert verify(world)[1]["verdict"] == verdict


def test_a_signed_export_is_not_checked_as_a_record(world):
    world.steward_list()
    world.sign()
    world.export()
    assert verify(world)[1]["verdict"] == "public-key-needed"
