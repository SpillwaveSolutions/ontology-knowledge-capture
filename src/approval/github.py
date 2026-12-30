"""Read one pull request from GitHub, and post one comment on it.

It talks to api.github.com itself and does not follow redirects, so the token goes to that host only.
"""
from __future__ import annotations

import http.client
import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.request
from urllib.parse import quote

from core.signed import AUTHOR_RE, HEAD_RE

API = "https://api.github.com"
MAX_BYTES = 20_000_000


class GitHubError(RuntimeError):
    """The message is the error code."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def token() -> str:
    for name in ("GH_TOKEN", "GITHUB_TOKEN"):
        if os.environ.get(name):
            return os.environ[name]
    gh = shutil.which("gh")
    try:
        t = subprocess.run([gh, "auth", "token", "--hostname", "github.com"], capture_output=True, text=True, timeout=30).stdout.strip() if gh else ""
    except (OSError, subprocess.TimeoutExpired):
        t = ""
    if not re.fullmatch(r"[\x21-\x7e]+", t):
        raise GitHubError("not-signed-in-to-github")
    return t


def _call(path: str, accept: str = "application/vnd.github+json", body: dict | None = None) -> bytes:
    req = urllib.request.Request(API + path, data=None if body is None else json.dumps(body).encode(), headers={
        "Accept": accept, "Authorization": f"Bearer {token()}", "User-Agent": "onkc", "X-GitHub-Api-Version": "2022-11-28",
        **({} if body is None else {"Content-Type": "application/json"})})
    try:
        with urllib.request.build_opener(_NoRedirect).open(req, timeout=30) as r:
            data = r.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as e:
        raise GitHubError("repository-moved" if e.code in (301, 302, 307, 308) else "not-found" if e.code == 404 else "github-refused")
    except (OSError, ValueError, http.client.HTTPException):  # URLError is an OSError. It also covers a certificate that does not check out
        raise GitHubError("github-unreachable")
    if len(data) > MAX_BYTES:
        raise GitHubError("file-too-large")
    return data


def _json(data: bytes):
    try:
        return json.loads(data)
    except (ValueError, RecursionError):
        raise GitHubError("unexpected-answer")


def pull(repository: str, pr: int) -> dict:
    """What approve needs to know about an open pull request. Raises GitHubError if it cannot be approved."""
    try:
        repo = _json(_call(f"/repos/{repository}"))
        p = _json(_call(f"/repos/{repository}/pulls/{pr}"))
        if repo["full_name"] != repository:
            raise GitHubError("another-repository")
        if p["state"] != "open":
            raise GitHubError("pull-request-not-open")
        if (p["head"]["repo"] or {}).get("full_name") != repository:
            raise GitHubError("pull-request-from-a-fork")
        out = {"repository": repository, "pr": pr, "head": p["head"]["sha"], "author": p["user"]["login"],
               "title": p["title"], "base": p["base"]["ref"], "draft": p["draft"] is True, "private": repo["private"] is True}
        if p["number"] != pr or not HEAD_RE.fullmatch(out["head"]) or not AUTHOR_RE.fullmatch(out["author"]) \
                or not isinstance(out["title"], str) or not isinstance(out["base"], str):
            raise GitHubError("unexpected-answer")
    except (ValueError, KeyError, TypeError, AttributeError):
        raise GitHubError("unexpected-answer")
    return out


def file(repository: str, path: str, ref: str) -> bytes:
    """The bytes of a file at one commit."""
    return _call(f"/repos/{repository}/contents/{quote(path)}?ref={ref}", accept="application/vnd.github.raw+json")


def comment(repository: str, pr: int, text: str) -> str:
    """Post a comment. Returns its address."""
    out = _json(_call(f"/repos/{repository}/issues/{pr}/comments", body={"body": text}))
    url = out.get("html_url") if isinstance(out, dict) else None
    if not isinstance(url, str) or not url.startswith("https://github.com/"):
        raise GitHubError("unexpected-answer")
    return url
