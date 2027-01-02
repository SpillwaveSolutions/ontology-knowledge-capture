"""An agent gets a folder without the refused sources and without the claims drafted from them (F-002, ticket 36)."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "tests")]

from conformance import outputs as O  # noqa: E402
from core.canon import sha256_hex  # noqa: E402
from git_project import commit_list  # noqa: E402

LOCKED = json.loads((O.CON / "evidence-scope.json").read_text())


def onkc(where, command, *args):
    r = subprocess.run([sys.executable, str(ROOT / "scripts/onkc"), command, *args], cwd=where / "project", capture_output=True, text=True)
    assert "Traceback" not in r.stderr, r.stderr
    return r.returncode, json.loads(r.stdout)


def pack(where, command, folder, *args):
    return onkc(where, command, "--manifest", f"{folder}/manifest.json", "--fixture-root", folder, *args)


def prepare(where, *args, out="pack"):
    return pack(where, "prepare", "../incoming", "--out", out, *args)


def refuse(where, error, *args, **kw):
    code, out = prepare(where, *args, **kw)
    assert (code, out["error"]) == (2, error), out
    assert sorted(p.name for p in (where / "project").iterdir()) == [".git", "onkc"]
    return out


def change(where, edit):
    f = where / "incoming/manifest.json"
    m = json.loads(f.read_text())
    edit(m, {e["entry_id"]: e for e in m["entries"]})
    f.write_text(json.dumps(m))


def everything(folder):
    return b"\n".join(str(p.relative_to(folder)).encode() + b"\n" + (p.read_bytes() if p.is_file() else b"") for p in sorted(folder.rglob("*")))


@pytest.fixture
def work(tmp_path):
    shutil.copytree(O.FIX, tmp_path / "incoming", ignore=shutil.ignore_patterns("expected"))
    (tmp_path / "project").mkdir()
    commit_list(tmp_path / "project", dict(LOCKED, scope_id="project"))
    return tmp_path


def test_the_new_folder_holds_nothing_of_a_refused_source(work):
    entry = next(e for e in json.loads((work / "incoming/manifest.json").read_text())["entries"] if e["entry_id"] == "restricted-policy")
    secret = (work / "incoming/sources/pkc/decisions/restricted.md").read_text()
    code, out = prepare(work)
    assert code == 0, out
    got = everything(work / "project/pack").decode()
    lines = {x.strip() for x in secret.split("---")[2].splitlines() if x.strip()}  # the text after the header, which holds common words
    assert lines and not [x for x in lines if x in got]
    for text in (entry["source_id"], entry["relative_path"], "restricted.md", entry["revision"], "DENIED"):
        assert text not in got and text not in json.dumps(out)
    m = json.loads((work / "project/pack/manifest.json").read_text())
    assert [(r["entry_id"], r["reason"], sorted(r)) for r in m["refused"]] == [("restricted-policy", "not-granted", ["entry_id", "reason", "ref"])]
    assert out["refusals"] == m["refused"] and "restricted-policy" not in [e["entry_id"] for e in m["entries"]]
    assert sorted(p.name for p in (work / "project").iterdir()) == [".git", "onkc", "pack"]
    assert not (work / "project/pack/review").exists() and not (work / "project/pack/revisions").exists()


def test_every_later_step_gives_the_same_result_as_before(work):
    assert prepare(work)[0] == 0
    shutil.copytree(work / "incoming", work / "project/old")
    old, new = (pack(work, "ingest", f) for f in ("old", "pack"))
    assert old == new and [(r["entry_id"], r["reason"]) for r in new[1]["refusals"]] == [("restricted-policy", "not-granted")]
    review = str(work / "incoming/review")
    for f in ("old", "pack"):
        assert pack(work, "render", f, "--dispositions", f"{review}/dispositions.json", "--out", f"{f}.md")[0] == 0
    assert (work / "project/old.md").read_bytes() == (work / "project/pack.md").read_bytes()
    a, b = (pack(work, "seal", f, "--review", review, "--state", f"state-{f}")[1] for f in ("old", "pack"))
    assert a == b and b["refusals"]


def test_a_new_folder_can_be_prepared_again(work):
    assert prepare(work)[0] == 0
    (work / "project/pack").rename(work / "first")
    code, out = pack(work, "prepare", "../first", "--out", "pack")
    assert code == 0 and everything(work / "first") == everything(work / "project/pack")
    assert [r["entry_id"] for r in out["refusals"]] == ["restricted-policy"]


def test_a_source_that_cannot_be_used_is_left_out_with_its_own_reason(work):
    (work / "incoming/sources/pkc/decisions/census.md").write_text("changed after the grant")
    code, out = prepare(work)
    assert code == 0 and ("census-rule", "sha256-mismatch") in [(r["entry_id"], r["reason"]) for r in out["refusals"]]
    assert b"changed after the grant" not in everything(work / "project/pack")
    assert ("census-rule", "sha256-mismatch") in [(r["entry_id"], r["reason"]) for r in pack(work, "ingest", "pack")[1]["refusals"]]


def test_a_link_to_a_refused_file_is_not_copied(work):
    f = work / "incoming/sources/dekc/lineage/roster.md"
    f.unlink()
    f.symlink_to(work / "incoming/sources/pkc/decisions/restricted.md")
    code, out = prepare(work)
    assert code == 0 and ("roster-path", "symlink") in [(r["entry_id"], r["reason"]) for r in out["refusals"]]
    assert not (work / "project/pack/sources/dekc/lineage/roster.md").exists()


@pytest.mark.parametrize("root", ["../beside", "ABSOLUTE", "sources/../sources"])
def test_a_granted_file_outside_the_incoming_folder_is_left_out(work, root):
    """The list can grant it, but it has no place in the new folder, and nothing may be written outside that."""
    shutil.copytree(work / "incoming/sources", work / "beside")
    root = str(work / "beside") if root == "ABSOLUTE" else root
    scope = json.loads(json.dumps(LOCKED))
    next(g for g in scope["grants"] if g["anchor"] == "census-rule")["root"] = root
    commit_list(work / "project", scope)
    change(work, lambda m, e: e["census-rule"].update(root=root))
    before = everything(work / "beside")
    code, out = prepare(work)
    assert code == 0 and ("census-rule", "path-escape") in [(r["entry_id"], r["reason"]) for r in out["refusals"]]
    assert everything(work / "beside") == before and sorted(os.listdir(work / "project")) == [".git", "onkc", "pack"]


def test_a_claim_with_a_wrong_value_is_reported_by_ingest(work):
    change(work, lambda m, e: e["census-rule"]["assertions"][0].update(object="text"))
    assert prepare(work)[0] == 0
    assert "invalid-value" in [r["reason"] for r in pack(work, "ingest", "pack")[1]["refusals"]]


def test_notes_and_records_from_a_refused_source_are_left_out(work):
    def edit(m, e):
        m["comment"] = "SECRET-1"
        m["subjects"] += [{"id": "SECRET-2", "type": "BusinessRule", "kind": "rule"}, {"id": "unused", "type": "BusinessRule", "kind": "rule", "note": "SECRET-3"}]
        e["restricted-policy"]["assertions"].append({"subject": "SECRET-2", "predicate": "label", "object": {"value": "x"}, "basis": "observed"})
        e["census-rule"]["note"] = "SECRET-4"
        e["census-rule"]["assertions"][0]["note"] = "SECRET-5"
    change(work, edit)
    assert prepare(work)[0] == 0
    assert b"SECRET" not in everything(work / "project/pack")
    assert b"unused" not in everything(work / "project/pack")
    (work / "project/pack").rename(work / "first")
    assert prepare(work)[1]["records_left_out"] == 2


@pytest.mark.parametrize("by", ["path", "copy", "link"])
def test_a_refused_section_of_a_granted_file_stops_it(work, by):
    def edit(m, e):
        new = dict(e["census-rule"], entry_id="private-part", anchor="private-part", assertions=[])
        if by == "copy":
            shutil.copy(work / "incoming/sources" / new["relative_path"], work / "incoming/sources/other.md")
            new["relative_path"] = "other.md"
        elif by == "link":
            (work / "incoming/sources/other.md").symlink_to(work / "incoming/sources" / new["relative_path"])
            new.update(relative_path="other.md", revision="0" * 64)
        else:
            new["relative_path"] = "./" + new["relative_path"]
        m["entries"].append(new)
    change(work, edit)
    assert refuse(work, "refused-section-in-a-granted-file")["entries"] == ["private-part"]


def test_the_report_names_sections_without_a_grant_in_a_copied_file(work):
    f = work / "incoming/sources/pkc/decisions/census.md"
    f.write_text(f.read_text() + "\n## Budget {#budget}\n\ntext\n")
    sha = sha256_hex(f.read_bytes())
    scope = json.loads(json.dumps(LOCKED))
    next(g for g in scope["grants"] if g["anchor"] == "census-rule")["revision"] = sha
    commit_list(work / "project", scope)
    change(work, lambda m, e: e["census-rule"].update(revision=sha, sha256=sha))
    code, out = prepare(work)
    assert code == 0 and out["other_sections"]["sources/pkc/decisions/census.md"] == ["budget"]


def test_a_granted_section_without_a_table_is_not_called_ungranted(work):
    """Its file is copied, because other sections of it can be used."""
    change(work, lambda m, e: e["registration-status-lifecycle"].update(kind="rows"))
    code, out = prepare(work)
    assert code == 0 and ("registration-status-lifecycle", "no-table") in [(r["entry_id"], r["reason"]) for r in out["refusals"]]
    assert "registration-status-lifecycle" not in json.dumps(out["other_sections"])


def two_sections(work, grant, entries):
    """x.md and y.md, each with the sections a and b. `grant` and `entries` name (file, section, revision or None for the one on disk)."""
    scope = json.loads(json.dumps(LOCKED))
    base = next(e for e in json.loads((work / "incoming/manifest.json").read_text())["entries"] if e["entry_id"] == "census-rule")
    sha = {}
    for f in ("x.md", "y.md"):
        (work / "incoming/sources" / f).write_text(f"## A {{#a}}\n\ntext {f}\n\n## B {{#b}}\n\nSECRET {f}\n")
        sha[f] = sha256_hex((work / "incoming/sources" / f).read_bytes())
    def make(f, anchor, rev):
        rev = rev or sha[f]
        return dict(base, entry_id=f"{f}-{anchor}", relative_path=f, anchor=anchor, revision=rev, sha256=rev)
    scope["grants"] += [{k: make(*g)[k] for k in scope["grants"][0]} for g in grant]
    commit_list(work / "project", scope)
    change(work, lambda m, e: m["entries"].extend(make(*x) for x in entries))
    return sha


OLD = "0" * 64


def test_a_section_with_an_outdated_grant_stops_it(work):
    """The file changed, and only one of its two grants was updated."""
    two_sections(work, [("x.md", "a", None), ("x.md", "b", OLD)], [("x.md", "a", None), ("x.md", "b", OLD)])
    assert refuse(work, "refused-section-in-a-granted-file")["entries"] == ["x.md-b"]


def test_an_outdated_grant_without_an_entry_is_reported(work):
    two_sections(work, [("x.md", "a", None), ("x.md", "b", OLD)], [("x.md", "a", None)])
    assert prepare(work)[1]["other_sections"]["sources/x.md"] == ["b"]


def test_a_second_section_with_a_granted_anchor_is_reported(work):
    f = work / "incoming/sources/x.md"
    two_sections(work, [], [])
    f.write_text("# A {#a}\n\ntext\n\n# Other {#a}\n\nSECRET\n")
    sha = sha256_hex(f.read_bytes())
    scope = json.loads(json.dumps(LOCKED))
    scope["grants"].append(dict(scope["grants"][0], relative_path="x.md", anchor="a", revision=sha))
    commit_list(work / "project", scope)
    grant = scope["grants"][-1]
    change(work, lambda m, e: m["entries"].append(dict(e["census-rule"], entry_id="x", sha256=sha, **grant)))
    assert prepare(work)[1]["other_sections"]["sources/x.md"] == ["a"]


def test_a_damaged_grant_leaves_no_folder(work):
    from core import prepare as P
    sha = two_sections(work, [("x.md", "a", None)], [("x.md", "a", None)])
    scope = json.loads((work / "project/onkc/evidence-scope.json").read_text())
    scope["grants"].append(dict(scope["grants"][-1], root=7, revision=sha["x.md"]))
    commit_list(work / "project", scope)
    with pytest.raises(TypeError):
        P.prepare(work / "incoming/manifest.json", work / "incoming", work / "project/pack", None)
    assert sorted(os.listdir(work / "project")) == [".git", "onkc"]


def test_a_granted_section_without_an_entry_is_not_called_ungranted(work):
    two_sections(work, [("x.md", "a", None), ("x.md", "b", None)], [("x.md", "a", None)])
    assert "sources/x.md" not in prepare(work)[1]["other_sections"]


def test_a_grant_in_another_file_does_not_cover_a_refused_section(work):
    sha = two_sections(work, [("x.md", "a", None), ("y.md", "b", None)], [("x.md", "a", None), ("y.md", "b", None)])
    change(work, lambda m, e: m["entries"].append(dict(e["x.md-a"], entry_id="bad", anchor="b", revision=sha["y.md"], sha256=sha["y.md"])))
    assert refuse(work, "refused-section-in-a-granted-file")["entries"] == ["bad"]


@pytest.mark.parametrize("edit", [{"relative_path": None}, {"relative_path": "."}, {"relative_path": "x" * 5000}, {"root": "wrong"}])
def test_a_refused_entry_that_leads_to_no_file_can_still_mean_a_copied_section(work, edit):
    two_sections(work, [("x.md", "a", None)], [("x.md", "a", None)])
    change(work, lambda m, e: m["entries"].append({k: v for k, v in (dict(e["x.md-a"], entry_id="bad", anchor="b", revision=OLD) | edit).items() if v}))
    assert refuse(work, "refused-section-in-a-granted-file")["entries"] == ["bad"]


def test_an_entry_id_that_is_not_text_stops_it(work):
    change(work, lambda m, e: e["restricted-policy"].update(entry_id=7))
    refuse(work, "invalid-manifest")


def test_a_refused_entry_can_lack_fields(work):
    def edit(m, e):
        for k in ("assertions", "root", "relative_path", "revision", "anchor"):
            del e["restricted-policy"][k]
    change(work, edit)
    code, out = prepare(work)
    assert code == 0 and [r["entry_id"] for r in out["refusals"]] == ["restricted-policy"]


@pytest.mark.parametrize("bad", [
    {"refused": None}, {"refused": [{"entry_id": "a", "reason": "SECRET", "ref": "ref_" + "0" * 16}]}, {"refused": [{"entry_id": "a", "reason": "symlink", "ref": "SECRET"}]},
    {"refused": [{"entry_id": "a", "reason": "symlink", "ref": "ref_" + "0" * 16, "note": "SECRET"}]}, {"refused": ["SECRET"]}, {"schema_version": 1}, {"schema_version": 3}])
def test_a_changed_list_of_refused_sources_is_an_error(work, bad):
    assert prepare(work)[0] == 0
    f = work / "project/pack/manifest.json"
    m = json.loads(f.read_text()) | bad
    f.write_text(json.dumps({k: v for k, v in m.items() if v is not None}))
    for command, more in (("ingest", ()), ("render", ("--out", "x.md")), ("seal", ("--review", "../incoming/review", "--state", "s"))):
        code, out = pack(work, command, "pack", *more)
        assert (code, out["error"]) == (2, "invalid-manifest") and "SECRET" not in json.dumps(out)
    (work / "project/pack").rename(work / "first")
    assert pack(work, "prepare", "../first", "--out", "pack")[1]["error"] == "invalid-manifest"


def test_names_that_are_one_file_on_many_disks_stop_it():
    from core import prepare as P
    P._check_names({"a/note.md": b"1", "a/Note.md": b"1", "b/note.md": b"2"})
    for one, two in (("note.md", "Note.md"), ("caf\u00e9.md", "cafe\u0301.md")):
        with pytest.raises(P.PrepareError, match="names-too-similar"):
            P._check_names({one: b"1", two: b"2"})


def test_such_names_stop_the_command(work):
    two_sections(work, [("x.md", "a", None)], [("x.md", "a", None)])
    if (work / "incoming/sources/X.md").exists():
        pytest.skip("this disk cannot hold both names")
    (work / "incoming/sources/X.md").write_text("## A {#a}\n\nother\n")
    sha = sha256_hex((work / "incoming/sources/X.md").read_bytes())
    scope = json.loads((work / "project/onkc/evidence-scope.json").read_text())
    scope["grants"].append(dict(scope["grants"][-1], relative_path="X.md", revision=sha))
    commit_list(work / "project", scope)
    change(work, lambda m, e: m["entries"].append(dict(e["x.md-a"], entry_id="other", relative_path="X.md", revision=sha, sha256=sha)))
    assert refuse(work, "names-too-similar")["files"] == ["sources/X.md", "sources/x.md"]


def test_it_never_replaces_or_adds_to_a_folder(work):
    for name in ("empty", "link"):
        (work / name).mkdir() if name == "empty" else (work / name).symlink_to("nowhere")
        refuse(work, "output-exists", out=f"../{name}")
    assert not list((work / "empty").iterdir())


def test_the_incoming_folder_must_be_out_of_the_project(work):
    refuse(work, "output-inside-evidence", out="../incoming/pack")
    shutil.copytree(work / "incoming", work / "project/in")
    code, out = pack(work, "prepare", "in", "--out", "pack")
    assert (code, out["error"]) == (2, "incoming-in-the-project") and not (work / "project/pack").exists()
    code, out = onkc(work, "prepare", "--manifest", "in/manifest.json", "--fixture-root", "../incoming", "--out", "pack")
    assert (code, out["error"]) == (2, "incoming-in-the-project")


def test_a_link_in_the_project_does_not_hide_where_the_incoming_folder_is(work):
    (work / "project/in").symlink_to(work / "incoming")
    code, out = pack(work, "prepare", "in", "--out", "pack")
    assert (code, out["error"]) == (2, "incoming-in-the-project") and not (work / "project/pack").exists()


def test_a_missing_parent_folder_is_not_made(work):
    refuse(work, "output-parent-missing", out="made/../pack")
    refuse(work, "output-parent-missing", out="made/pack")


def test_the_source_list_is_the_one_of_the_project_with_the_new_folder(work):
    code, out = prepare(work, out="../outside")
    assert (code, out["error"]) == (2, "output-not-in-a-project") and "--out" in out["note"] and not (work / "outside").exists()
    wide = work / "incoming/wide.json"
    wide.write_text(json.dumps(LOCKED))
    refuse(work, "scope-not-the-project-list", "--scope", str(wide))


def test_no_granted_source_means_no_folder(work):
    commit_list(work / "project", dict(LOCKED, grants=[]))
    assert len(refuse(work, "no-evidence")["refusals"]) > 5


def test_a_failed_write_leaves_no_folder(work, monkeypatch):
    from core import prepare as P
    monkeypatch.setattr(Path, "rename", lambda *a: (_ for _ in ()).throw(OSError("disk full")))
    with pytest.raises(OSError):
        P.prepare(work / "incoming/manifest.json", work / "incoming", work / "project/pack", None)
    assert sorted(os.listdir(work / "project")) == [".git", "onkc"]


def test_the_locked_example_works_without_a_project(tmp_path):
    (tmp_path / "project").mkdir()
    scope = str(O.CON / "evidence-scope.json")
    code, out = pack(tmp_path, "prepare", str(O.FIX), "--scope", scope, "--out", "pack")
    assert code == 0, out
    assert pack(tmp_path, "ingest", "pack", "--scope", scope)[1] == pack(tmp_path, "ingest", str(O.FIX), "--scope", scope)[1]
