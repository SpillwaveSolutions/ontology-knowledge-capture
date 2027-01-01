"""The list of sources an agent may read comes from one committed file in the project (F-017, ticket 35)."""
import hashlib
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
from core import trust  # noqa: E402
from git_project import LIST, commit_list, git  # noqa: E402

LOCKED = json.loads((O.CON / "evidence-scope.json").read_text())


def run(repo, command, *args, env=None):
    r = subprocess.run([sys.executable, str(ROOT / "scripts/onkc"), command, "--manifest", "pack/manifest.json", "--fixture-root", "pack", *args],
                       cwd=repo, capture_output=True, text=True, env={**os.environ, **(env or {})})
    assert "Traceback" not in r.stderr, r.stderr
    return r.returncode, json.loads(r.stdout)


def wider(repo):
    """The locked list plus the source that it refuses."""
    entry = next(e for e in json.loads((repo / "pack/manifest.json").read_text())["entries"] if e["entry_id"] == "restricted-policy")
    return dict(LOCKED, grants=LOCKED["grants"] + [{k: entry[k] for k in ("family", "source_id", "root", "relative_path", "revision", "anchor")}])


@pytest.fixture
def project(tmp_path):
    repo = tmp_path / "project"
    shutil.copytree(O.FIX, repo / "pack", ignore=shutil.ignore_patterns("expected"))
    # Other bytes than the locked list of the invented example, which is known by its hash.
    commit_list(repo, dict(LOCKED, scope_id="project"))
    return repo


def refused(got, error):
    code, out = got
    assert (code, out["error"]) == (2, error), out
    assert out["expected"].endswith("onkc/evidence-scope.json") and "claims" not in out


def test_the_committed_list_admits_what_it_grants(project):
    code, out = run(project, "ingest")
    assert code == 0 and [(r["entry_id"], r["reason"]) for r in out["refusals"]] == [("restricted-policy", "not-granted")]
    assert len(out["claims"]) == 59
    assert run(project, "ingest", "--scope", str(LIST)) == (code, out)


def test_the_report_names_the_commit_that_last_changed_the_list(project):
    first = git(project, "rev-parse", "HEAD")
    (project / "notes.md").write_text("x")
    git(project, "add", "notes.md")
    git(project, "commit", "-q", "-m", "other")
    src = run(project, "ingest")[1]["scope_source"]
    assert (src["path"], src["commit"], src["author"]) == (LIST.as_posix(), first, "Dana Example")
    assert src["sha256"] == hashlib.sha256((project / LIST).read_bytes()).hexdigest() and src["date"]
    assert "history" not in src and "dana@example.com" not in json.dumps(src)


def test_render_and_seal_name_the_commit_and_the_sealed_version_keeps_it(project):
    assert run(project, "render", "--dispositions", "pack/review/dispositions.json", "--out", "doc.md")[1]["scope_source"]["author"] == "Dana Example"
    code, out = run(project, "seal", "--review", "pack/review", "--state", "state")
    assert code == 0
    kept = json.loads((project / "state/snapshots" / f"{out['digest']}.json").read_text())
    assert kept["scope_source"] == out["scope_source"] and kept["scope_source"]["commit"] == git(project, "rev-parse", "HEAD")
    # A squash or a rebase gives the same list another commit. The version is the same, and it can be sealed again.
    git(project, "commit", "-q", "--amend", "-m", "squashed")
    code, again = run(project, "seal", "--review", "pack/review", "--state", "state")
    assert (code, again["digest"]) == (0, out["digest"])


@pytest.mark.parametrize("command,more", [("ingest", []), ("render", ["--out", "doc.md"]), ("seal", ["--review", "pack/review", "--state", "state", "--test-state"])])
def test_a_wider_copy_at_another_path_is_refused(project, command, more):
    (project / "mine.json").write_text(json.dumps(wider(project)))
    refused(run(project, command, "--scope", "mine.json", *more), "scope-not-the-project-list")
    assert not (project / "doc.md").exists() and not (project / "state").exists()


def test_a_list_in_the_pack_is_refused(project):
    (project / "pack/scope.json").write_text(json.dumps(wider(project)))
    refused(run(project, "ingest", "--scope", "pack/scope.json"), "scope-not-the-project-list")
    # A pack that is a repository of its own would bring its own list.
    commit_list(project / "pack", wider(project))
    refused(run(project, "ingest"), "scope-inside-evidence")


@pytest.mark.parametrize("staged", [False, True])
def test_a_list_with_uncommitted_changes_is_refused_before_a_source_is_opened(project, staged):
    (project / LIST).write_text(json.dumps(wider(project)))
    if staged:
        git(project, "add", str(LIST))
    for f in (project / "pack/sources").rglob("*.md"):
        f.unlink()  # an opened source would now give another error
    refused(run(project, "ingest"), "scope-not-committed")


def test_a_list_that_was_never_committed_or_was_deleted_is_refused(project):
    (project / LIST).unlink()
    refused(run(project, "ingest"), "scope-not-committed")
    git(project, "rm", "-q", "--cached", str(LIST))
    git(project, "commit", "-q", "-m", "remove")
    refused(run(project, "ingest"), "scope-not-committed")
    (project / LIST).write_text(json.dumps(LOCKED | {"scope_id": "x"}))
    refused(run(project, "ingest"), "scope-not-committed")


def test_a_link_in_place_of_the_list_is_refused(project):
    (project / "mine.json").write_text(json.dumps(wider(project)))
    (project / LIST).unlink()
    (project / LIST).symlink_to("../mine.json")
    refused(run(project, "ingest"), "scope-not-committed")
    commit_list(project)
    refused(run(project, "ingest"), "scope-not-committed")


def test_evidence_outside_a_repository_gives_a_clear_error(project):
    shutil.rmtree(project / ".git")
    code, out = run(project, "ingest")
    assert (code, out["error"]) == (2, "evidence-not-in-a-project")


def test_a_repository_without_a_commit_is_refused(project):
    shutil.rmtree(project / ".git")
    git(project, "init", "-q")
    refused(run(project, "ingest"), "scope-not-committed")


def test_git_variables_of_the_caller_do_not_choose_the_project(project, tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    commit_list(other, wider(project))
    code, out = run(project, "ingest", env={"GIT_DIR": str(other / ".git"), "GIT_WORK_TREE": str(other)})
    assert code == 0 and len(out["claims"]) == 59


def test_a_replaced_object_does_not_change_the_committed_list(project):
    old = git(project, "rev-parse", f"HEAD:{LIST.as_posix()}")
    (project / LIST).write_text(json.dumps(wider(project)))
    git(project, "replace", old, git(project, "hash-object", "-w", str(LIST)))
    refused(run(project, "ingest"), "scope-not-committed")


@pytest.mark.parametrize("text", ["[", "{}", '{"scope_id": "a", "scope_id": "b", "actor": "c", "grants": []}', '{"scope_id": "a", "actor": "b", "grants": [{}]}', "[]"])
def test_a_list_that_cannot_be_read_is_refused(project, text):
    (project / LIST).write_text(text)
    commit_list(project)
    refused(run(project, "ingest"), "scope-unreadable")


def test_a_shallow_clone_says_that_its_history_is_cut(project, tmp_path):
    (project / "notes.md").write_text("x")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "other")
    git(tmp_path, "clone", "-q", "--depth", "1", project.as_uri(), str(tmp_path / "clone"))
    assert run(tmp_path / "clone", "ingest")[1]["scope_source"]["history"] == "shallow"


def test_line_endings_of_the_working_copy_do_not_count(project):
    (project / LIST).write_text(json.dumps(LOCKED | {"scope_id": "x"}, indent=1))
    commit_list(project)
    (project / LIST).write_bytes((project / LIST).read_bytes().replace(b"\n", b"\r\n"))
    assert run(project, "ingest")[0] == 0


def test_only_the_exact_locked_list_of_the_invented_example_works_from_any_path(tmp_path):
    """The REL-001 gate runs without a repository. Its list grants only pinned, invented sources."""
    assert trust.EXAMPLE_LIST == json.loads((O.CON / "lock.json").read_text())["inventory"]["contracts/rel-001/v1/evidence-scope.json"]
    shutil.copytree(O.FIX, tmp_path / "pack")
    shutil.copyfile(O.CON / "evidence-scope.json", tmp_path / "list.json")
    code, out = run(tmp_path, "ingest", "--scope", "list.json")
    assert code == 0 and "scope_source" not in out
    (tmp_path / "list.json").write_text(json.dumps(wider(tmp_path)))
    assert run(tmp_path, "ingest", "--scope", "list.json")[1]["error"] == "evidence-not-in-a-project"
