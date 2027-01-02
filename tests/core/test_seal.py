"""seal refuses a review document that is not the one for its claims, and a file that is not clean JSON (F-004, F-016, ticket 33)."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from conformance import outputs as O  # noqa: E402
from core.ingest import ingest  # noqa: E402
from core.pipeline import given_dispositions, load_json  # noqa: E402
from core.review import ReviewSource, decide  # noqa: E402
from core.snapshot import build_records, seal  # noqa: E402
from core.store import Store  # noqa: E402

SCOPE = str(O.CON / "evidence-scope.json")


@pytest.fixture
def pack(tmp_path):
    shutil.copytree(O.FIX, tmp_path / "pack", ignore=shutil.ignore_patterns("expected"))
    return tmp_path


def onkc(where, command, *args):
    r = subprocess.run([sys.executable, str(ROOT / "scripts/onkc"), command, *args], cwd=where, capture_output=True, text=True)
    assert "Traceback" not in r.stderr, r.stderr
    return r.returncode, json.loads(r.stdout)


def source(where, command, *args):
    return onkc(where, command, "--manifest", "pack/manifest.json", "--fixture-root", "pack", "--scope", SCOPE, *args)


def run_seal(where, *args):
    return source(where, "seal", "--review", "pack/review", "--state", "state", *args)


def refused(where, error):
    """seal and prepare stop with this error, and seal makes no state folder."""
    code, out = run_seal(where)
    assert (code, out["error"]) == (2, error), out
    assert not (where / "state").exists()
    return out


def edit(f, change):
    d = json.loads(f.read_text())
    change(d)
    f.write_text(json.dumps(d))


@pytest.mark.parametrize("text", ["# Everything is fine\n", None, ""])
@pytest.mark.parametrize("more", [(), ("--test-state",)])
def test_a_changed_review_document_is_not_sealed(pack, text, more):
    f = pack / "pack/review/ontology.md"
    f.write_text(f.read_text() + "\n" if text is None else text)
    code, out = run_seal(pack, *more)
    assert (code, out["error"]) == (2, "review-text-mismatch") and not (pack / "state").exists()


def test_the_document_that_render_writes_is_sealed(pack):
    assert source(pack, "render", "--dispositions", "pack/review/dispositions.json", "--out", "new.md")[0] == 0
    shutil.copy(pack / "new.md", pack / "pack/review/ontology.md")
    assert run_seal(pack)[0] == 0


def test_a_test_folder_refuses_an_old_version_with_another_document(pack):
    """ONKC 0.2.0 and earlier could seal one."""
    cand = ingest(load_json(O.FIX / "manifest.json"), O.FIX, O.scope())
    recs = build_records(cand, load_json(O.FIX / "review/dispositions.json")["dispositions"])
    snap = seal(cand, recs, O.scope(), {"review/ontology.md": b"# Something else\n"})
    store = Store(pack / "state", test=True)
    store.put(snap)
    replay = load_json(O.CON / "review-replay.json")
    ev = ReviewSource(replay).events["ev-steward-approves-a"]
    replay["pull_requests"] = json.loads(json.dumps(replay["pull_requests"]))
    rec = decide(ev, ReviewSource(replay), load_json(O.CON / "steward-roster.json"), None)
    store.record(rec | {"outcome": "approved", "snapshot_digest": snap["digest"]})
    assert store.approved() == [snap["digest"]]
    out = onkc(pack, "resolve", "--state", "state", "--term", "enrolled", "--purpose", "advising-outreach", "--as-of", "2026-10-01")[1]
    assert out["reason"] == "review-text-mismatch" and "members" not in out
    code, out = onkc(pack, "export", "--state", "state", "--out", "out")
    assert code == 4 and out["verdict"] == "refuse:review-text-mismatch" and not (pack / "out").exists()


@pytest.mark.parametrize("name", ["manifest.json", "review/dispositions.json"])
def test_a_repeated_key_is_named(pack, name):
    f = pack / "pack" / name
    f.write_text(f.read_text().replace("{", '{"schema_version": 1, ', 1))
    out = refused(pack, "invalid-json")
    assert (out["reason"], out["key"]) == ("repeated-key", "schema_version") and out["file"].endswith(name)


@pytest.mark.parametrize("data,reason", [
    (b"{", "not-json"), (b"", "not-json"), (b"[]", "not-an-object"), (b"[" * 100_000, "not-json"), (b"\xff\xfe\x00", "not-json"),
    (b'{"a": NaN}', "not-json"), (b'{"a": 1e999}', "not-json"), (b'{"a": "\\ud800"}', "not-json")])
def test_a_file_that_is_not_a_json_object(pack, data, reason):
    (pack / "pack/manifest.json").write_bytes(data)
    assert refused(pack, "invalid-json")["reason"] == reason
    for command, more in (("ingest", ()), ("render", ("--out", "x.md")), ("prepare", ("--out", "new"))):
        code, out = source(pack, command, *more)
        assert (code, out["error"]) == (2, "invalid-json")


@pytest.mark.parametrize("change,where", [
    (lambda m: m.pop("entries"), "entries"), (lambda m: m.pop("subjects"), "subjects"), (lambda m: m.pop("ontology_id"), "ontology_id"),
    (lambda m: m["subjects"].append(3), "subjects[12]"), (lambda m: m["subjects"][0].pop("kind"), "subjects[0]"),
    (lambda m: m["entries"].insert(0, "SECRET"), "entries[0]"), (lambda m: m["entries"][0].pop("kind"), "entries[0]"),
    (lambda m: m["entries"][0].update(anchor=["SECRET"]), "entries[0]"), (lambda m: m["entries"][0].update(assertions={}), "entries[0]"),
    (lambda m: m["entries"][0]["assertions"][0].pop("object"), "entries[0].assertions[0]"),
    (lambda m: m["entries"][0]["assertions"][0].update(predicate=["SECRET"]), "entries[0].assertions[0]")])
def test_a_part_with_a_wrong_field_is_located(pack, change, where):
    edit(pack / "pack/manifest.json", change)
    out = refused(pack, "invalid-manifest")
    assert out["where"].split("[")[0] == where.split("[")[0] and "SECRET" not in json.dumps(out)
    if "12" not in where:
        assert out["where"] == where
    for command, more in (("ingest", ()), ("prepare", ("--out", "new"))):
        assert source(pack, command, *more)[1]["error"] == "invalid-manifest"


def test_a_claim_about_a_record_that_is_not_listed(pack):
    edit(pack / "pack/manifest.json", lambda m: m["entries"][0]["assertions"][0].update(subject="NOWHERE"))
    out = refused(pack, "invalid-manifest")
    assert out["reason"] == "claim-without-record" and out["where"].endswith("#registration-grain")
    assert source(pack, "render", "--out", "x.md")[1]["error"] == "invalid-manifest"


@pytest.mark.parametrize("change", [lambda d: d.pop("dispositions"), lambda d: d["dispositions"].append(3),
                                    lambda d: d["dispositions"][0].pop("credited"), lambda d: d["dispositions"][0].update(rationale=3)])
def test_dispositions_with_a_wrong_field(pack, change):
    edit(pack / "pack/review/dispositions.json", change)
    assert refused(pack, "invalid-json")["reason"] == "wrong-shape"


def test_the_locked_dispositions_have_the_right_shape():
    for f in O.FIX.rglob("dispositions.json"):
        given_dispositions(load_json(f), str(f))
