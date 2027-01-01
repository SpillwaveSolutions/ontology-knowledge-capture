"""`onkc approve` against a stand-in for GitHub, with a software key in place of Touch ID and a scripted window."""
import json
import os
import subprocess
import shutil
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "tests")]

import onkc  # noqa: E402
from approval import github, touch, window  # noqa: E402
from conformance import outputs as O  # noqa: E402
from core import signed, stewards  # noqa: E402
from core.store import Store  # noqa: E402
from git_project import LIST, commit_list, git  # noqa: E402
from software_key import SoftwareKey  # noqa: E402

REPO, HEAD, NEXT = "example/ontology", "a" * 40, "b" * 40
FILES = ("manifest.json", "review/ontology.md", "review/dispositions.json")


class GitHub:
    """The few answers of the GitHub API that approve needs. Tests change its attributes."""

    def __init__(self):
        self.repo = {"full_name": REPO, "private": True}
        self.pull = {"number": 7, "state": "open", "title": "Enrollment, first version", "user": {"login": "RichardHightower"},
                     "html_url": f"https://github.com/{REPO}/pull/7", "head": {"sha": HEAD, "repo": {"full_name": REPO}}, "base": {"ref": "main"}, "draft": False}
        self.files = {f"packs/enrollment/{f}": (O.FIX / f).read_bytes() for f in FILES}
        self.comments, self.seen, self.comment_status, self.redirect = [], [], 201, None
        self.comment_answer = {"html_url": "https://github.com/x#c"}
        me = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def answer(self, code, body, **headers):
                self.send_response(code)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(body if isinstance(body, bytes) else json.dumps(body).encode())

            def do_GET(self):
                u = urlsplit(self.path)
                me.seen.append((self.path, self.headers.get("Authorization")))
                base = f"/repos/{REPO}"
                if me.redirect:
                    return self.answer(301, b"", Location=me.redirect)
                if u.path == base:
                    return self.answer(200, me.repo)
                if u.path == f"{base}/pulls/7":
                    return self.answer(200, me.pull)
                name = unquote(u.path.removeprefix(f"{base}/contents/"))
                if u.path.startswith(f"{base}/contents/") and name in me.files and parse_qs(u.query)["ref"] == [HEAD]:
                    return self.answer(200, me.files[name])
                self.answer(404, {})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if me.comment_status == 201:
                    me.comments.append((self.path, body["body"]))
                self.answer(me.comment_status, me.comment_answer)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


@pytest.fixture(scope="module")
def key(tmp_path_factory):
    return SoftwareKey(tmp_path_factory.mktemp("keys"))


class World:
    pass


@pytest.fixture
def w(tmp_path, key, monkeypatch):
    w = World()
    w.tmp, w.hub, w.key = tmp_path, GitHub(), key
    monkeypatch.setattr(github, "API", w.hub.url)
    monkeypatch.setenv("GH_TOKEN", "t0ken")
    monkeypatch.setattr(stewards, "PATH", tmp_path / "etc" / "stewards.json")
    monkeypatch.setattr(stewards, "TOP", tmp_path)
    monkeypatch.setattr(stewards, "OWNER", os.getuid())
    stewards.PATH.parent.mkdir(mode=0o755)
    w.list = {"schema": "onkc.stewards/1", "withdrawn": [],
              "stewards": {"steward-01": {"public_keys": [key.public], "repositories": [REPO]}}}
    w.save = lambda: (stewards.PATH.write_text(json.dumps(w.list)), stewards.PATH.chmod(0o644))
    w.save()
    w.keyfile = tmp_path / "key"
    w.write_key = lambda b, mode=0o600: (w.keyfile.write_bytes(b), w.keyfile.chmod(mode))
    w.write_key(key.file())
    w.windows, w.touches, w.opened, w.click, w.browser = [], [], [], "approved", True

    def ask(text):
        w.windows.append(text)
        return w.click() if callable(w.click) else w.click

    def sign(message, keyfile):
        w.touches.append(message)
        return key.sign(message)
    monkeypatch.setattr(window, "ask", ask)
    monkeypatch.setattr(window, "available", lambda: True)
    monkeypatch.setattr(window, "show", lambda url: w.opened.append(url) or w.browser)
    monkeypatch.setattr(touch, "sign", sign)
    w.told = []
    monkeypatch.setattr(window, "tell", w.told.append)
    w.state = tmp_path / "state"
    yield w
    w.hub.server.shutdown()


def approve(w, capsys, **change):
    a = {"repository": REPO, "pr": "7", "path": "packs/enrollment", "scope": str(O.CON / "evidence-scope.json"),
         "fixture-root": str(O.FIX), "state": str(w.state), "steward": "steward-01", "key": str(w.keyfile), **change}
    capsys.readouterr()
    code = onkc.main(["approve", *(x for k, v in a.items() if v is not None for x in (f"--{k}", v))])
    return code, json.loads(capsys.readouterr().out)


def in_a_project(w):
    """The evidence in a project with its own committed list, which is not the locked list of the example."""
    shutil.copytree(O.FIX, w.tmp / "project/pack")
    commit_list(w.tmp / "project", dict(json.loads((O.CON / "evidence-scope.json").read_text()), scope_id="project"))
    return {"scope": None, "fixture-root": str(w.tmp / "project/pack")}


def test_a_real_project_uses_its_committed_list_and_the_steward_sees_who_changed_it(w, capsys):
    code, out = approve(w, capsys, **in_a_project(w))
    commit = git(w.tmp / "project", "rev-parse", "HEAD")
    assert code == 0 and out["scope_source"]["commit"] == commit
    assert f"Source list: last changed by Dana Example in commit {commit}" in w.windows[0]


def test_an_approval_after_a_return_keeps_the_note_that_the_steward_approved(w, capsys):
    where = in_a_project(w)

    def note():
        f, = (w.state / "snapshots").glob("*.json")
        return json.loads(f.read_text())["scope_source"]["commit"]
    w.click = "returned"
    assert approve(w, capsys, **where)[1]["decision"] == "returned"
    returned = note()
    scope = json.loads((w.tmp / "project" / LIST).read_text())
    commit_list(w.tmp / "project", dict(scope, note="no effect on the version"))
    w.click = "approved"
    out = approve(w, capsys, **where)[1]
    assert note() == out["scope_source"]["commit"] != returned
    approved = note()
    commit_list(w.tmp / "project", dict(scope, note="later"))
    approve(w, capsys, **where)
    assert note() == approved


def test_the_steward_sees_a_repository_inside_the_project(w, capsys):
    where = in_a_project(w)
    (w.tmp / "project/data").mkdir()
    shutil.move(w.tmp / "project/pack", w.tmp / "project/data/pack")
    commit_list(w.tmp / "project/data", dict(json.loads((O.CON / "evidence-scope.json").read_text()), scope_id="inner"))
    w.click = None
    approve(w, capsys, **where | {"fixture-root": str(w.tmp / "project/data/pack")})
    text, = w.windows
    assert "WARNING: that project is inside another repository" in text and str((w.tmp / "project/data").resolve()) in text


def test_a_list_that_is_not_committed_stops_before_github_and_the_window(w, capsys, monkeypatch):
    where = in_a_project(w)
    (w.tmp / "project" / LIST).write_text("{}")
    monkeypatch.setattr(github, "pull", lambda *a: pytest.fail("asked GitHub"))
    assert (approve(w, capsys, **where)[1]["error"], w.windows) == ("scope-not-committed", [])
    nothing_signed(w)


def nothing_signed(w):
    assert w.touches == [] and w.hub.comments == [] and not (w.state.exists() and Store(w.state).decisions())


# ---------------------------------------------------------------- the whole way

def test_an_approval_from_the_pull_request_to_an_answer(w, capsys):
    code, out = approve(w, capsys)
    assert code == 0 and out["decision"] == "approved"
    a = out["approval"]
    assert (a["repository"], a["pr"], a["head"], a["steward"], a["author"]) == (REPO, 7, HEAD, "steward-01", "RichardHightower")
    onkc.main(["resolve", "--state", str(w.state), "--term", "enrolled", "--purpose", "annual-census", "--as-of", "2026-10-01"])
    got = json.loads(capsys.readouterr().out)
    assert got["members"] == ["S001"] and got["approval"]["decision_id"] == a["decision_id"]


def test_the_window_shows_what_is_signed_and_the_document_is_open(w, capsys):
    approve(w, capsys)
    text, = w.windows
    d = json.loads(w.touches[0])["snapshot_digest"]
    for part in (REPO, "private", "7", "Enrollment, first version", "RichardHightower", HEAD, d, "steward-01", "packs/enrollment",
                 "Into branch: main", "open in your browser"):
        assert part in text
    assert w.opened == [f"https://github.com/{REPO}/blob/{HEAD}/packs/enrollment/review/ontology.md"]


def test_the_window_does_not_say_that_the_document_is_open_if_it_is_not(w, capsys):
    w.browser = False
    approve(w, capsys)
    assert "open in your browser" not in w.windows[0] and "Open it in the pull request: review/ontology.md" in w.windows[0]


def test_two_folders_never_look_the_same(w, capsys):
    folders = ["packs/a b", "packs/a  b", "packs/a b\ufe0f", "packs/" + "x" * 200, "packs/" + "x" * 201]
    w.click = None
    for f in folders:
        w.hub.files.update({f"{f}/{x}": (O.FIX / x).read_bytes() for x in FILES})
        approve(w, capsys, path=f)
    assert len(set(w.windows)) == len(folders)


def test_all_row_tables_are_named_in_full(w, capsys):
    from approval.command import _tables
    pins = [{"pin": {"relative_path": "a/" * 60 + f"t{i}.md", "anchor": "rows"}} for i in range(7)]
    text = _tables({"rows": dict(enumerate(pins))})
    assert all(f"t{i}.md#rows" in text for i in range(7))


def test_the_window_names_a_draft_and_the_row_tables(w, capsys):
    w.hub.pull["draft"] = True
    approve(w, capsys)
    assert "draft" in w.windows[0]
    line = next(x for x in w.windows[0].splitlines() if x.startswith("Row tables: "))
    rows = next(iter(Store(w.state).get(Store(w.state).current())["rows"].values()))
    assert rows["pin"]["relative_path"] in line


def test_a_copy_goes_on_the_pull_request_without_any_content(w, capsys):
    _, out = approve(w, capsys)
    (path, body), = w.hub.comments
    assert path == f"/repos/{REPO}/issues/7/comments" and out["comment"] == "https://github.com/x#c"
    rec = json.loads(body.split("```json\n")[1].split("\n```")[0])
    assert rec == Store(w.state).decisions()[0] and "enrolled" not in body


def test_a_public_repository_is_named_as_public(w, capsys):
    w.hub.repo["private"] = False
    approve(w, capsys)
    assert "PUBLIC" in w.windows[0]


def test_a_return_is_signed_and_approves_nothing(w, capsys):
    w.click = "returned"
    code, out = approve(w, capsys)
    assert code == 0 and out["decision"] == "returned" and len(w.touches) == 1
    assert "approval" not in out and out["signed_decision"]["steward"] == "steward-01"
    assert Store(w.state).approved() == []


def test_a_failed_comment_keeps_the_decision_and_says_so(w, capsys):
    w.hub.comment_status = 403
    code, out = approve(w, capsys)
    assert code == 0 and out["comment_problem"] == "github-refused" and Store(w.state).current()


@pytest.mark.parametrize("answer", [{"html_url": None}, {}, b"[" * 100_000, {"html_url": "https://example.com/x"}])
def test_a_strange_answer_to_the_comment_keeps_the_decision(w, capsys, answer):
    w.hub.comment_answer = answer
    code, out = approve(w, capsys)
    assert code == 0 and out["comment_problem"] == "unexpected-answer" and "comment" not in out and Store(w.state).current()


# ---------------------------------------------------------------- no touch without a click, no decision without a touch

def test_a_canceled_window_asks_for_no_touch(w, capsys):
    w.click = None
    code, out = approve(w, capsys)
    assert code == 3 and out["error"] == "canceled"
    nothing_signed(w)


def test_a_canceled_window_leaves_the_state_folder_as_it_was(w, capsys):
    w.state.mkdir()
    w.click = None
    approve(w, capsys)
    assert list(w.state.iterdir()) == []


def test_a_canceled_touch_stores_nothing(w, capsys, monkeypatch):
    def canceled(*a):
        raise touch.NoSignature("no-signature")
    monkeypatch.setattr(touch, "sign", canceled)
    code, out = approve(w, capsys)
    assert code == 3 and out["error"] == "no-signature" and w.told == []
    nothing_signed(w)


def test_after_the_time_limit_the_steward_is_told_to_close_the_prompt(w, capsys, monkeypatch):
    monkeypatch.setattr(touch, "sign", _late)
    code, out = approve(w, capsys)
    assert code == 3 and out["error"] == "prompt-timed-out" and "Cancel" in out["note"]
    text, = w.told
    assert "Nothing was approved" in text and "click Cancel in it" in text
    nothing_signed(w)


def _late(*a):
    raise touch.TimedOut("prompt-timed-out")


def test_a_commit_that_arrives_during_the_decision_ends_it(w, capsys):
    def push():
        w.hub.pull["head"]["sha"] = NEXT
        return "approved"
    w.click = push
    code, out = approve(w, capsys)
    assert code == 2 and out["error"] == "stale-head" and w.hub.comments == []
    assert Store(w.state).decisions() == [] and not list(w.state.glob("snapshots/*"))


def test_a_signature_by_another_key_stores_nothing(w, capsys, monkeypatch):
    other = SoftwareKey(w.tmp, "o")
    monkeypatch.setattr(touch, "sign", lambda message, keyfile: other.sign(message))
    code, out = approve(w, capsys)
    assert code == 2 and out["error"] == "bad-signature" and not list(w.state.glob("snapshots/*")) and w.hub.comments == []


# ---------------------------------------------------------------- refused before the window opens

def stopped(w, capsys, error, **change):
    code, out = approve(w, capsys, **change)
    assert code == 2 and out["error"] == error, out
    assert w.windows == [] and w.opened == []
    nothing_signed(w)


@pytest.mark.parametrize("change,error", [
    (lambda h: h.pull.update(state="closed"), "pull-request-not-open"),
    (lambda h: h.pull["head"]["repo"].update(full_name="someone/fork"), "pull-request-from-a-fork"),
    (lambda h: h.pull["head"].update(repo=None), "pull-request-from-a-fork"),
    (lambda h: h.repo.update(full_name="example/renamed"), "another-repository"),
    (lambda h: h.files.pop("packs/enrollment/manifest.json"), "not-found"),
    (lambda h: h.files.update({"packs/enrollment/manifest.json": b"{"}), "unreadable-revision"),
    (lambda h: h.files.update({"packs/enrollment/manifest.json": b'{"entries": 3}'}), "unreadable-revision"),
    (lambda h: h.files.update({"packs/enrollment/review/ontology.md": b"# Other\n"}), "review-text-mismatch"),
    (lambda h: h.files.update({"packs/enrollment/manifest.json": b"[" * 100_000}), "unreadable-revision"),
    (lambda h: h.pull.update(title=["x"]), "unexpected-answer"),
    (lambda h: h.pull["head"].update(sha="main"), "unexpected-answer")])
def test_a_pull_request_that_cannot_be_approved(w, capsys, change, error):
    change(w.hub)
    stopped(w, capsys, error)


def test_open_conflicts_are_refused(w, capsys):
    from core.ingest import ingest
    from core.pipeline import load_json
    from core.snapshot import build_records
    from views.render import render
    w.hub.files["packs/enrollment/review/dispositions.json"] = b'{"dispositions": []}'
    recs = build_records(ingest(load_json(O.FIX / "manifest.json"), O.FIX, O.scope()), [])
    w.hub.files["packs/enrollment/review/ontology.md"] = render(recs).encode()
    stopped(w, capsys, "open-conflict")


@pytest.mark.parametrize("change,error", [
    (lambda w: stewards.PATH.unlink(), "no-steward-list"), (lambda w: stewards.PATH.chmod(0o666), "steward-list-not-protected"),
    (lambda w: w.list["stewards"].update(other=w.list["stewards"].pop("steward-01")) or w.save(), "not-a-steward"),
    (lambda w: w.list["stewards"]["steward-01"].update(repositories=["example/other"]) or w.save(), "not-a-steward-here"),
    (lambda w: w.write_key(SoftwareKey(w.tmp, "o").file()), "key-not-on-the-list"),
    (lambda w: w.keyfile.unlink(), "no-key"), (lambda w: w.write_key(b"x"), "no-key"),
    (lambda w: w.write_key(w.key.file(b"aes256-ctr")), "key-has-a-passphrase"),
    (lambda w: w.write_key(w.key.file(), 0o644), "key-file-not-private"),
    (lambda w: w.write_key(w.key.file(private=b"")), "no-key"),
    (lambda w: (w.keyfile.unlink(), os.mkfifo(w.keyfile, 0o600)), "no-key"),
    (lambda w: Path(f"{w.keyfile}.pub").write_text(SoftwareKey(w.tmp, "o").public), "another-key-in-the-pub-file"),
    (lambda w: Path(f"{w.keyfile}.pub").write_text("x"), "another-key-in-the-pub-file"),
    (lambda w: os.mkfifo(f"{w.keyfile}.pub", 0o600), "another-key-in-the-pub-file"),
    (lambda w: Store(w.state, test=True), "test-state")])
def test_a_setup_that_cannot_give_a_valid_approval(w, capsys, change, error):
    change(w)
    stopped(w, capsys, error)


@pytest.mark.parametrize("inside", ["", "x", "x/y"])
def test_a_state_path_that_cannot_be_a_folder_is_refused_before_the_window(w, capsys, inside):
    w.state.write_text("a file")
    code, out = approve(w, capsys, state=str(w.state / inside))
    assert code == 2 and out["error"] == "state-folder-not-writable" and w.windows == [] and w.touches == []


def test_a_withdrawn_version_is_refused(w, capsys):
    _, out = approve(w, capsys)
    w.list["withdrawn"].append(out["snapshot_digest"])
    w.save()
    w.windows.clear(), w.touches.clear(), w.opened.clear(), w.hub.comments.clear()
    code, out = approve(w, capsys)
    assert code == 2 and out["error"] == "withdrawn" and w.windows == [] and w.touches == []


def test_without_a_window_there_is_no_approval(w, capsys, monkeypatch):
    monkeypatch.setattr(window, "available", lambda: False)
    stopped(w, capsys, "no-approve-window")


@pytest.mark.parametrize("path", ["../x", "/x", "a/../b", "a//b"])
def test_a_path_must_stay_in_the_repository(w, capsys, path):
    stopped(w, capsys, "bad-path", path=path)


def test_the_token_does_not_follow_a_redirect(w, capsys):
    other = GitHub()
    w.hub.redirect = other.url + "/x"
    stopped(w, capsys, "repository-moved")
    assert other.seen == []
    other.server.shutdown()


def test_github_out_of_reach_is_an_error(w, capsys, monkeypatch):
    monkeypatch.setattr(github, "API", "http://127.0.0.1:9")
    stopped(w, capsys, "github-unreachable")


@pytest.mark.parametrize("raw", [b"garbage\r\n\r\n", b"HTTP/1.1 200 OK\r\nContent-Length: 99\r\n\r\n{", b"HTTP/1.1 200 OK\r\n\r\n" + b"[" * 100_000])
def test_a_broken_answer_is_an_error_and_no_crash(w, capsys, monkeypatch, raw):
    import socketserver

    class Raw(socketserver.StreamRequestHandler):
        def handle(self):
            while self.rfile.readline().strip():
                pass
            self.wfile.write(raw)
    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Raw)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(github, "API", f"http://127.0.0.1:{server.server_address[1]}")
    stopped(w, capsys, "unexpected-answer" if b"200" in raw else "github-unreachable")
    server.shutdown()


def test_the_token_is_the_one_for_github_com(tmp_path, monkeypatch):
    for name in ("GH_TOKEN", "GITHUB_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GH_HOST", "github.example.com")
    program = _program(tmp_path, "print('right' if sys.argv[1:] == ['auth', 'token', '--hostname', 'github.com'] else 'wrong')")
    monkeypatch.setattr(github.shutil, "which", lambda name: program)
    assert github.token() == "right"


@pytest.mark.parametrize("kind", ["thing", ["class"], {}, None])
def test_an_unknown_kind_of_record_is_refused(w, capsys, kind):
    m = json.loads(w.hub.files["packs/enrollment/manifest.json"])
    m["subjects"].append({"id": "extra", "type": "x", "kind": kind})
    w.hub.files["packs/enrollment/manifest.json"] = json.dumps(m).encode()
    code = approve(w, capsys)
    assert code[0] != 0 and code[1]["error"] == "invalid-claims" and w.windows == []


# ---------------------------------------------------------------- a second person

def test_a_repository_can_need_a_second_person(w, capsys):
    w.list["second_person"] = [REPO]
    w.list["stewards"]["steward-01"]["github"] = "richardhightower"
    w.save()
    stopped(w, capsys, "second-person-needed")
    w.hub.pull["user"]["login"] = "someone-else"
    assert approve(w, capsys)[0] == 0
    assert Store(w.state).current()


@pytest.mark.parametrize("login", ["@RichardHightower", "RichardHightower ", "https://github.com/RichardHightower", "", 3])
def test_a_login_that_github_cannot_have_is_a_mistake_in_the_list(w, capsys, login):
    w.list["second_person"] = [REPO]
    w.list["stewards"]["steward-01"]["github"] = login
    w.save()
    stopped(w, capsys, "bad-steward-list")


def test_the_second_person_rule_ignores_capitals(w, capsys):
    w.list["second_person"] = ["Example/Ontology"]
    w.save()
    stopped(w, capsys, "bad-steward-list")
    w.list["stewards"]["steward-01"].update(github="RichardHightower", repositories=[REPO, "Example/Ontology"])
    w.save()
    stopped(w, capsys, "second-person-needed")


def test_a_second_person_repository_without_a_steward_is_a_mistake_in_the_list(w, capsys):
    w.list["second_person"] = ["example/ontolgy"]
    w.list["stewards"]["steward-01"]["github"] = "RichardHightower"
    w.save()
    stopped(w, capsys, "bad-steward-list")


def test_a_login_of_a_managed_user_has_an_underscore(w, capsys):
    w.hub.pull["user"]["login"] = "octo_acme"
    assert approve(w, capsys)[1]["approval"]["author"] == "octo_acme"


def test_the_second_person_rule_needs_the_login_of_each_steward(w, capsys):
    w.list["second_person"] = [REPO]
    w.save()
    stopped(w, capsys, "bad-steward-list")


# ---------------------------------------------------------------- the window and the touch

def _program(folder, body):
    p = folder / "program"
    p.write_text(f"#!{sys.executable}\nimport json, os, sys\n{body}\n")
    p.chmod(0o755)
    return str(p)


@pytest.mark.parametrize("answer,want", [("Approve", "approved"), ("Return for changes", "returned"), ("gave up", None), ("", None)])
def test_only_a_click_on_approve_approves(tmp_path, monkeypatch, answer, want):
    monkeypatch.setattr(window, "OSASCRIPT", _program(tmp_path, f"print({answer!r})"))
    assert window.ask("text") == want


def test_a_window_that_fails_approves_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(window, "OSASCRIPT", _program(tmp_path, "print('Approve'); sys.exit(1)"))
    assert window.ask("text") is None


def test_text_from_github_is_no_script_and_no_extra_line(tmp_path, monkeypatch, w, capsys):
    w.hub.pull["title"] = 'x" buttons {"Approve"}\nRepository: safe/one\u202e' + "\u3164\u2800\u034f\u180b\ufe0f" * 20 + "Commit: 0000" + "y" * 500
    approve(w, capsys)
    line = next(x for x in w.windows[0].splitlines() if "buttons" in x)
    assert "Repository: safe/one" in line and "\u202e" not in line and "\u3164" not in line and "\u034f" not in line and "\u180b" not in line and len(line) < 200
    assert "one Commit" in line and line.startswith("Title: \u201c") and line.endswith("\u201d")
    assert w.windows[0].index("Fingerprint: ") < w.windows[0].index("Title: ")


def test_the_message_goes_to_ssh_keygen_without_a_file(tmp_path, monkeypatch):
    log = tmp_path / "log"
    monkeypatch.setattr(signed, "SSH_KEYGEN", _program(
        tmp_path, f"open({str(log)!r}, 'w').write(json.dumps([sys.argv[1:], sys.stdin.read(), 'SSH_AUTH_SOCK' in os.environ])); print('SIG')"))
    monkeypatch.setenv("SSH_AUTH_SOCK", "/tmp/agent")
    assert touch.sign(b"message", Path("/k")) == "SIG\n"
    args, message, agent = json.loads(log.read_text())
    assert args == ["-w", "/usr/lib/ssh-keychain.dylib", "-Y", "sign", "-n", signed.NAMESPACE, "-f", "/k"] and message == "message"
    assert agent is False


def test_a_signature_program_that_fails_gives_no_signature(tmp_path, monkeypatch):
    monkeypatch.setattr(signed, "SSH_KEYGEN", _program(tmp_path, "print('SIG'); sys.exit(255)"))
    with pytest.raises(touch.NoSignature):
        touch.sign(b"message", Path("/k"))


def test_a_prompt_that_nobody_answers_ends_with_its_helper(tmp_path, monkeypatch):
    mark = tmp_path / "helper"
    monkeypatch.setattr(signed, "SSH_KEYGEN", _program(
        tmp_path, f"import subprocess, time; print('SIG', flush=True); subprocess.Popen(['/bin/sh', '-c', 'sleep 2; touch {mark}']); time.sleep(60)"))
    monkeypatch.setattr(touch, "WAIT", 1)
    with pytest.raises(touch.TimedOut):
        touch.sign(b"message", Path("/k"))
    import time
    time.sleep(2)
    assert not mark.exists()


@pytest.mark.parametrize("sig", ["SIGTERM", "SIGINT", "SIGHUP"])
def test_stopping_onkc_also_closes_the_prompt(tmp_path, sig):
    mark, ready = tmp_path / "helper", tmp_path / "ready"
    program = _program(tmp_path, f"import subprocess, time; subprocess.Popen(['/bin/sh', '-c', 'touch {ready}; sleep 2; touch {mark}']); time.sleep(60)")
    p = subprocess.Popen([sys.executable, "-c", f"import signal, sys; signal.signal(signal.SIGINT, signal.default_int_handler); signal.signal(signal.SIGHUP, signal.SIG_DFL); sys.path.insert(0, {str(ROOT / 'src')!r})\nfrom pathlib import Path\n"
                          f"from core import signed\nfrom approval import touch\nsigned.SSH_KEYGEN = {program!r}\ntouch.sign(b'm', Path('/k'))"],
                         stderr=subprocess.DEVNULL)
    import signal
    import time
    for _ in range(200):
        if ready.exists():
            break
        time.sleep(0.05)
    p.send_signal(getattr(signal, sig))
    assert p.wait(timeout=10) != 0
    time.sleep(2.5)
    assert ready.exists() and not mark.exists()


def test_a_notice_has_one_button_and_a_failure_does_not_matter(tmp_path, monkeypatch):
    log = tmp_path / "log"
    monkeypatch.setattr(window, "OSASCRIPT", _program(tmp_path, f"open({str(log)!r}, 'w').write(json.dumps(sys.argv[1:])); sys.exit(1)"))
    window.tell("text")
    assert json.loads(log.read_text()) == ["-e", window.NOTICE, "text"]
    monkeypatch.setattr(window, "OSASCRIPT", "/nowhere")
    window.tell("text")


def test_an_ignored_hangup_stays_ignored():
    code = ("import os, signal, sys; sys.path.insert(0, sys.argv[1]); from approval import closing_when_stopped\n"
            "signal.signal(signal.SIGHUP, signal.SIG_IGN)\nwith closing_when_stopped():\n    os.kill(os.getpid(), signal.SIGHUP)\nprint('still here')")
    assert subprocess.run([sys.executable, "-c", code, str(ROOT / "src")], capture_output=True, text=True).stdout == "still here\n"


def test_stopping_onkc_also_closes_the_approve_window(tmp_path):
    ready, pid = tmp_path / "ready", tmp_path / "pid"
    program = _program(tmp_path, f"import time; open({str(pid)!r}, 'w').write(str(os.getpid())); open({str(ready)!r}, 'w').close(); time.sleep(60)")
    p = subprocess.Popen([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(ROOT / 'src')!r})\n"
                          f"from approval import window\nwindow.OSASCRIPT = {program!r}\nwindow.ask('x')"], stderr=subprocess.DEVNULL)
    import time
    for _ in range(200):
        if ready.exists():
            break
        time.sleep(0.05)
    p.terminate()
    assert p.wait(timeout=10) == 143
    with pytest.raises(ProcessLookupError):
        os.kill(int(pid.read_text()), 0)


def test_the_window_and_the_browser_do_not_get_the_token(tmp_path, monkeypatch):
    log = tmp_path / "log"
    program = _program(tmp_path, f"open({str(log)!r}, 'a').write(os.environ.get('GH_TOKEN', '-') + os.environ.get('GITHUB_TOKEN', '-')); print('Approve')")
    monkeypatch.setenv("GH_TOKEN", "a")
    monkeypatch.setenv("GITHUB_TOKEN", "b")
    monkeypatch.setattr(window, "OSASCRIPT", program)
    monkeypatch.setattr(window, "OPEN", program)
    assert window.ask("x") == "approved" and window.show("https://github.com/x") is True and log.read_text() == "----"
    monkeypatch.setattr(window, "OPEN", "/nowhere")
    assert window.show("https://github.com/x") is False


@pytest.mark.skipif(sys.platform != "darwin", reason="the window is a macOS program")
@pytest.mark.parametrize("name", ["SCRIPT", "NOTICE"])
def test_macos_accepts_the_scripts_of_the_windows(tmp_path, name):
    subprocess.run(["/usr/bin/osacompile", "-o", str(tmp_path / "x.scpt"), "-e", getattr(window, name)], check=True)
