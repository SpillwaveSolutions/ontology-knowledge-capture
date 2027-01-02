"""The list of people who can approve, with their public keys and the approvals they withdrew.

It is one fixed file that belongs to root. No option and no environment variable points to
another one: a program that runs as the user could then bring its own list.

    {"schema": "onkc.stewards/1",
     "stewards": {"<id>": {"public_keys": ["sk-ecdsa-sha2-nistp256@openssh.com AAAA..."], "repositories": ["owner/name"]}},
     "withdrawn": ["<decision id, or the digest of a version>"]}

Optional: "second_person": ["owner/name"] lists repositories where a steward cannot decide on their own pull request. Each
steward of such a repository then needs "github": "<login>".

While this list is on a computer, each ontology needs a signature there. Optional: "record_is_enough": ["<ontology ID>"]
names the ontologies for which an accepted record in Git is enough.
"""
from __future__ import annotations

import base64
import json
import os
import re
import stat
import struct
import subprocess
import sys
from pathlib import Path

PATH = Path("/etc/onkc/stewards.json")
TOP = Path("/")  # PATH, and each folder from here down to it, must belong to OWNER, and nobody else may write there
OWNER = 0
SCHEMA = "onkc.stewards/1"

# The key type of Touch ID and of hardware keys: the private half stays in hardware, and a signature records the touch.
# Another key could sign without a person.
KEY_TYPE = "sk-ecdsa-sha2-nistp256@openssh.com"
ID_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
REPOSITORY_RE = re.compile(r"[A-Za-z0-9-]+/[A-Za-z0-9._-]+")
LOGIN = r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}"  # a name with an underscore belongs to a managed user
HEX64_RE = re.compile(r"[0-9a-f]{64}")


class StewardError(RuntimeError):
    """The list cannot be used, so nothing counts as approved."""
    never = False  # did this computer never have a list?


def strings(b: bytes, n: int) -> tuple[list[bytes], bytes]:
    """The first n length-prefixed strings of an SSH structure, and what follows them."""
    out = []
    for _ in range(n):
        size = struct.unpack(">I", b[:4])[0]
        if len(b) < 4 + size:
            raise ValueError("short")
        out.append(b[4:4 + size])
        b = b[4 + size:]
    return out, b


def public_key(text: str) -> str:
    """'<type> <base64>' of an OpenSSH public key line, without its comment. ValueError if it cannot be a steward's key."""
    parts = text.split()
    if len(parts) < 2 or parts[0] != KEY_TYPE:
        raise ValueError("not a hardware-backed key")
    blob = base64.b64decode(parts[1], validate=True)
    try:
        (kind, curve, point, application), rest = strings(blob, 4)
    except struct.error:
        raise ValueError("not a public key")
    if rest or kind != KEY_TYPE.encode() or curve != b"nistp256" or len(point) != 65 or point[0] != 4 or not application:
        raise ValueError("not a public key")
    return f"{parts[0]} {base64.b64encode(blob).decode()}"


class RepeatedKey(ValueError):
    def __init__(self, key: str):
        super().__init__("a name is used twice")
        self.key = key


def no_duplicates(pairs):
    """For json.loads: refuse an object that uses a name twice, because another reader could take the other value."""
    out = dict(pairs)
    if len(out) != len(pairs):
        names = [k for k, _ in pairs]
        raise RepeatedKey(next(k for k in names if names.count(k) > 1))
    return out


def _parse(text: str) -> dict:
    d = json.loads(text, object_pairs_hook=no_duplicates)
    if not isinstance(d, dict) or set(d) - {"second_person", "record_is_enough"} != {"schema", "stewards", "withdrawn"} or d["schema"] != SCHEMA:
        raise ValueError("unknown layout")
    if not isinstance(d["withdrawn"], list) or not all(isinstance(x, str) and HEX64_RE.fullmatch(x) for x in d["withdrawn"]):
        raise ValueError("withdrawn")
    second = d.get("second_person", [])
    if not isinstance(second, list) or not all(isinstance(r, str) and REPOSITORY_RE.fullmatch(r) for r in second):
        raise ValueError("second_person")
    second = {r.casefold() for r in second}  # GitHub does not tell capitals apart
    enough = d.get("record_is_enough", [])
    if not isinstance(enough, list) or not all(isinstance(x, str) and x.strip() for x in enough):
        raise ValueError("record_is_enough")
    seen, people = set(), {}
    for who, entry in d["stewards"].items():
        if not ID_RE.fullmatch(who) or not isinstance(entry, dict) or set(entry) - {"github"} != {"public_keys", "repositories"}:
            raise ValueError("steward")
        keys, repos = entry["public_keys"], entry["repositories"]
        if not isinstance(keys, list) or not isinstance(repos, list) or not keys or not repos:
            raise ValueError("steward")
        if not all(isinstance(r, str) and REPOSITORY_RE.fullmatch(r) for r in repos):
            raise ValueError("repository")
        if "github" in entry and not (isinstance(entry["github"], str) and re.fullmatch(LOGIN, entry["github"])):
            raise ValueError("github")
        if {r.casefold() for r in repos} & second and "github" not in entry:
            raise ValueError("github")
        keys = [public_key(k) for k in keys]
        if len(set(keys)) != len(keys) or seen & set(keys):
            raise ValueError("a key is used twice")
        seen |= set(keys)
        people[who] = {"public_keys": keys, "repositories": repos, "github": entry.get("github")}
    if second - {r.casefold() for p in people.values() for r in p["repositories"]}:
        raise ValueError("second_person")  # a misspelled name would turn the rule off without a word
    return {"stewards": people, "withdrawn": set(d["withdrawn"]), "second_person": second, "record_is_enough": set(enough)}


def _has_acl(listing: str) -> bool:
    """Does the output of macOS `ls -lde` show an access control list? Without output the answer is yes."""
    lines = listing.splitlines()
    return not lines or any(re.match(r"\s*\d+: ", x) or x.split()[0].endswith("+") for x in lines if x.strip())


def _protected(path: Path) -> bool:
    """Do the path, and each folder above it up to TOP, belong to OWNER with no one else allowed to write?"""
    top = Path(os.path.realpath(TOP))
    if sys.platform == "darwin":  # the mode bits do not show an access control list there. On Linux they do.
        chain = [str(p) for p in (path, *path.parents) if p == top or top in p.parents]
        ls = subprocess.run(["/bin/ls", "-lde", *chain], capture_output=True, text=True, timeout=30)
        if ls.returncode or _has_acl(ls.stdout):
            return False
    while True:
        st = os.stat(path)
        if st.st_uid != OWNER or st.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
            return False
        if path == top:
            return True
        if path == path.parent:
            return False
        path = path.parent


def here() -> dict | None:
    """The list, or None if this computer never had one. Raises StewardError for a list that is lost or cannot be used."""
    try:
        return load()
    except StewardError as e:
        if e.never or str(e) == "unsupported-system":
            return None
        raise


def load() -> dict:
    """{"stewards": {id: {"public_keys", "repositories", "github"}}, "withdrawn": set, "second_person": set, "record_is_enough": set}. Raises StewardError if it cannot be trusted."""
    if os.name != "posix":
        raise StewardError("unsupported-system")
    real = Path(os.path.realpath(PATH))
    try:
        # Not PATH.exists(): it also says no for a folder that this user may not open.
        try:
            os.lstat(PATH)
        except (FileNotFoundError, NotADirectoryError):
            # A folder without the list means that the list was lost, not that there never was one.
            e = StewardError("no-steward-list")
            e.never = not os.path.lexists(PATH.parent)
            raise e
        # /etc itself is a link on macOS. The file and its own folder must not be links, so that no link leads through a
        # folder that somebody else can write.
        if PATH.is_symlink() or PATH.parent.is_symlink() or not real.is_file() or not _protected(real):
            raise StewardError("steward-list-not-protected")
        text = real.read_text(encoding="utf-8")
    except (OSError, subprocess.TimeoutExpired):
        raise StewardError("steward-list-unreadable")
    except UnicodeDecodeError:
        raise StewardError("bad-steward-list")
    try:
        return _parse(text)
    except (ValueError, TypeError, AttributeError, KeyError, RecursionError):
        raise StewardError("bad-steward-list")
