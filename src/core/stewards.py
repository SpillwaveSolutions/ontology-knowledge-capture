"""The list of people who can approve, with their public keys and the approvals they withdrew.

It is one fixed file that belongs to root. No option and no environment variable points to
another one: a program that runs as the user could then bring its own list.

    {"schema": "onkc.stewards/1",
     "stewards": {"<id>": {"public_keys": ["sk-ecdsa-sha2-nistp256@openssh.com AAAA..."], "repositories": ["owner/name"]}},
     "withdrawn": ["<decision id>"]}
"""
from __future__ import annotations

import base64
import json
import os
import re
import stat
import struct
from pathlib import Path

PATH = Path("/etc/onkc/stewards.json")
TOP = Path("/")  # PATH, and each folder from here down to it, must belong to OWNER, and nobody else may write there
OWNER = 0
SCHEMA = "onkc.stewards/1"

# Key types whose private half stays in hardware and that record a touch. Another key could sign without a person.
KEY_TYPES = ("sk-ecdsa-sha2-nistp256@openssh.com", "sk-ssh-ed25519@openssh.com")
ID_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
REPOSITORY_RE = re.compile(r"[A-Za-z0-9-]+/[A-Za-z0-9._-]+")
HEX64_RE = re.compile(r"[0-9a-f]{64}")


class StewardError(RuntimeError):
    """The list cannot be used, so nothing counts as approved."""


def public_key(text: str) -> str:
    """'<type> <base64>' of an OpenSSH public key line, without its comment. ValueError if it cannot be a steward's key."""
    parts = text.split()
    if len(parts) < 2 or parts[0] not in KEY_TYPES:
        raise ValueError("not a hardware-backed key")
    blob = base64.b64decode(parts[1], validate=True)
    name = parts[0].encode()
    if not blob.startswith(struct.pack(">I", len(name)) + name) or len(blob) < len(name) + 40:
        raise ValueError("not a public key")
    return f"{parts[0]} {base64.b64encode(blob).decode()}"


def _no_duplicates(pairs):
    out = dict(pairs)
    if len(out) != len(pairs):
        raise ValueError("a name is used twice")
    return out


def _parse(text: str) -> dict:
    d = json.loads(text, object_pairs_hook=_no_duplicates)
    if not isinstance(d, dict) or set(d) != {"schema", "stewards", "withdrawn"} or d["schema"] != SCHEMA:
        raise ValueError("unknown layout")
    if not isinstance(d["withdrawn"], list) or not all(isinstance(x, str) and HEX64_RE.fullmatch(x) for x in d["withdrawn"]):
        raise ValueError("withdrawn")
    seen, people = set(), {}
    for who, entry in d["stewards"].items():
        if not ID_RE.fullmatch(who) or not isinstance(entry, dict) or set(entry) != {"public_keys", "repositories"}:
            raise ValueError("steward")
        keys, repos = entry["public_keys"], entry["repositories"]
        if not isinstance(keys, list) or not isinstance(repos, list) or not keys or not repos:
            raise ValueError("steward")
        if not all(isinstance(r, str) and REPOSITORY_RE.fullmatch(r) for r in repos):
            raise ValueError("repository")
        keys = [public_key(k) for k in keys]
        if len(set(keys)) != len(keys) or seen & set(keys):
            raise ValueError("a key is used twice")
        seen |= set(keys)
        people[who] = {"public_keys": keys, "repositories": repos}
    return {"stewards": people, "withdrawn": set(d["withdrawn"])}


def _protected(path: Path) -> bool:
    """Do the path, and each folder above it up to TOP, belong to OWNER with no one else allowed to write?"""
    top = Path(os.path.realpath(TOP))
    while True:
        st = os.stat(path)
        if st.st_uid != OWNER or st.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
            return False
        if path == top:
            return True
        if path == path.parent:
            return False
        path = path.parent


def load() -> dict:
    """{"stewards": {id: {"public_keys", "repositories"}}, "withdrawn": set}. Raises StewardError if it cannot be trusted."""
    if os.name != "posix":
        raise StewardError("unsupported-system")
    real = Path(os.path.realpath(PATH))
    try:
        if not PATH.exists():
            raise StewardError("no-steward-list")
        # The folder that holds PATH counts too: whoever can write there can swap the file for a link.
        if not real.is_file() or not _protected(real) or not _protected(Path(os.path.realpath(PATH.parent))):
            raise StewardError("steward-list-not-protected")
        text = real.read_text(encoding="utf-8")
    except OSError:
        raise StewardError("steward-list-unreadable")
    except UnicodeDecodeError:
        raise StewardError("bad-steward-list")
    try:
        return _parse(text)
    except (ValueError, TypeError, AttributeError, KeyError, RecursionError):
        raise StewardError("bad-steward-list")
