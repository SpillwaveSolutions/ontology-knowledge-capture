"""Signed decisions: a steward's hardware key signs one statement about one revision.

The statement names the repository, pull request, commit, digest, decision, steward and time. The signature is an
OpenSSH signature (`ssh-keygen -Y sign`) over the RFC 8785 JSON of the statement. ssh-keygen checks it. ONKC also
checks the touch flag, because ssh-keygen accepts a signature that was made without a touch.
"""
from __future__ import annotations

import base64
import datetime as _dt
import os
import re
import struct
import subprocess

from .canon import digest, jcs
from .stewards import HEX64_RE, ID_RE, LOGIN, REPOSITORY_RE, strings

ENVELOPE = "onkc.signed-decision/1"
SCHEMA = "onkc.decision-statement/1"
NAMESPACE = "onkc-approval-v1"
SSH_KEYGEN = "/usr/bin/ssh-keygen"  # a fixed path: a program named ssh-keygen earlier on PATH could accept anything
DECISIONS = ("approved", "returned", "rejected")
FIELDS = {"schema", "repository", "pr", "head", "snapshot_digest", "tables_digest", "author", "decision", "steward",
          "decided_at"}
AUTHOR_RE = re.compile(LOGIN + r"(\[bot\])?")
HEAD_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
TIME = "%Y-%m-%dT%H:%M:%SZ"
CLOCK_SLACK = _dt.timedelta(minutes=5)
BEGIN, END = "-----BEGIN SSH SIGNATURE-----", "-----END SSH SIGNATURE-----"
TOUCHED = 0x01
MAX_KEYS_TEXT = 12000  # fits in a pipe on macOS and Linux
MAX_SIGNATURE = 4000
GOOD, BAD = 0, 255  # the exit codes of ssh-keygen


class DecisionError(ValueError):
    """The decision does not count. The message is the reason code."""


def statement(*, repository: str, pr: int, head: str, author: str, snapshot_digest: str, tables_digest: str, decision: str,
              steward: str, decided_at: str) -> dict:
    return {"schema": SCHEMA, "repository": repository, "pr": pr, "head": head, "author": author, "snapshot_digest": snapshot_digest,
            "tables_digest": tables_digest,
            "decision": decision, "steward": steward, "decided_at": decided_at}


def tables_digest(snap: dict) -> str:
    """Names the row tables of a snapshot. They are not part of the snapshot digest, so a decision names them too."""
    return digest({name: entry["pin"] for name, entry in snap["rows"].items()})


def statement_bytes(st: dict) -> bytes:
    """The bytes that the steward signs."""
    return jcs(st).encode("utf-8")


def decision_id(st: dict) -> str:
    """Names one decision. A withdrawal lists it, so the same decision cannot come back. A new touch has a new time, and a new id."""
    return digest(st)


def record(st: dict, signature: str) -> dict:
    return {"envelope": ENVELOPE, "statement": st, "signature": signature}


def _time(text: str) -> _dt.datetime:
    t = _dt.datetime.strptime(text, TIME)
    if t.strftime(TIME) != text:
        raise ValueError("time")
    return t


def _well_formed(rec) -> bool:
    if not isinstance(rec, dict) or set(rec) != {"envelope", "statement", "signature"} or not isinstance(rec["signature"], str):
        return False
    st = rec["statement"]
    if not isinstance(st, dict) or set(st) != FIELDS or st["schema"] != SCHEMA or type(st["pr"]) is not int or st["pr"] < 1:
        return False
    if not all(isinstance(v, str) for k, v in st.items() if k != "pr"):
        return False
    try:
        _time(st["decided_at"])
    except ValueError:
        return False
    return bool(st["decision"] in DECISIONS and REPOSITORY_RE.fullmatch(st["repository"]) and HEAD_RE.fullmatch(st["head"])
                and HEX64_RE.fullmatch(st["snapshot_digest"]) and HEX64_RE.fullmatch(st["tables_digest"])
                and len(rec["signature"]) <= MAX_SIGNATURE and ID_RE.fullmatch(st["steward"]) and AUTHOR_RE.fullmatch(st["author"]) and st["pr"] < 2**53)


def _open(signature: str) -> tuple[str, bool]:
    """The signature in one normal form, and its touch flag. ValueError if it is not a signature by a hardware key."""
    lines = signature.strip().splitlines()
    if len(lines) < 3 or lines[0] != BEGIN or lines[-1] != END:
        raise ValueError("armor")
    raw = base64.b64decode("".join(lines[1:-1]), validate=True)
    if raw[:10] != b"SSHSIG" + struct.pack(">I", 1):
        raise ValueError("header")
    fields, rest = strings(raw[10:], 5)  # public key, namespace, reserved, hash, signature
    (kind, _), tail = strings(fields[4], 2)
    if rest or not kind.startswith(b"sk-") or len(tail) != 5:  # flags, then a 4-byte counter
        raise ValueError("signature")
    text = base64.b64encode(raw).decode()
    body = [text[i:i + 70] for i in range(0, len(text), 70)]
    return "\n".join([BEGIN, *body, END, ""]), bool(tail[0] & TOUCHED)


def _verify(message: bytes, armored: str, who: str, keys: list[str]) -> bool:
    """Ask ssh-keygen. It gets the trusted keys and the signature through pipes: another program of the same user could
    change a file between the moment that ONKC writes it and the moment that ssh-keygen reads it."""
    allowed = "".join(f'{who} namespaces="{NAMESPACE}" {k}\n' for k in keys)
    if len(allowed) > MAX_KEYS_TEXT:
        raise DecisionError("cannot-check-signature")
    fds = []
    try:
        for text in (allowed, armored):
            r, w = os.pipe()
            fds.append(r)
            with open(w, "wb") as f:
                f.write(text.encode("ascii"))
        done = subprocess.run([SSH_KEYGEN, "-Y", "verify", "-f", f"/dev/fd/{fds[0]}", "-I", who, "-n", NAMESPACE,
                               "-s", f"/dev/fd/{fds[1]}"],
                              input=message, capture_output=True, timeout=30, env={"LC_ALL": "C"}, pass_fds=fds)
    except (OSError, subprocess.TimeoutExpired):
        raise DecisionError("cannot-check-signature")
    finally:
        for fd in fds:
            os.close(fd)
    if done.returncode not in (GOOD, BAD):  # it was stopped, so there is no answer
        raise DecisionError("cannot-check-signature")
    return done.returncode == GOOD


def check_steward(st: dict, people: dict) -> dict:
    """The list's entry for this steward. Raise DecisionError if the steward cannot decide on this pull request."""
    who = people["stewards"].get(st["steward"])
    if who is None:
        raise DecisionError("not-a-steward")
    if st["repository"] not in who["repositories"]:
        raise DecisionError("not-a-steward-here")
    if st["repository"].casefold() in people["second_person"] and st["author"].casefold() == who["github"].casefold():
        raise DecisionError("second-person-needed")
    return who


def check(rec, people: dict) -> dict:
    """Return the statement if the decision counts under this steward list. Raise DecisionError if not.

    It needs a known steward for that repository, a valid signature by one of the steward's keys, made with a touch,
    and no withdrawal."""
    if not isinstance(rec, dict) or rec.get("envelope") != ENVELOPE:
        raise DecisionError("not-signed")
    if not _well_formed(rec):
        raise DecisionError("malformed-decision")
    st = rec["statement"]
    try:
        armored, touched = _open(rec["signature"])
    except (ValueError, struct.error):
        raise DecisionError("malformed-decision")
    who = check_steward(st, people)
    if {decision_id(st), st["snapshot_digest"]} & people["withdrawn"]:
        raise DecisionError("withdrawn")
    if not _verify(statement_bytes(st), armored, st["steward"], who["public_keys"]):
        raise DecisionError("bad-signature")
    if not touched:
        raise DecisionError("no-touch")
    if _time(st["decided_at"]) > _dt.datetime.now(_dt.timezone.utc).replace(tzinfo=None) + CLOCK_SLACK:
        raise DecisionError("decided-in-the-future")
    return st


def summary(st: dict) -> dict:
    """What an answer or an export says about its approval."""
    return {"kind": "signed", "decision_id": decision_id(st),
            **{k: st[k] for k in ("steward", "repository", "pr", "head", "author", "decided_at")}}
