"""Signed decisions: a steward's hardware key signs one statement about one revision.

The statement names the repository, pull request, commit, digest, decision, steward and time. The signature is an
OpenSSH signature (`ssh-keygen -Y sign`) over the RFC 8785 JSON of the statement. ssh-keygen checks it. ONKC also
checks the touch flag, because ssh-keygen accepts a signature that was made without a touch.
"""
from __future__ import annotations

import base64
import datetime as _dt
import re
import struct
import subprocess
import tempfile
from pathlib import Path

from .canon import digest, jcs
from .stewards import HEX64_RE, ID_RE, REPOSITORY_RE

ENVELOPE = "onkc.signed-decision/1"
SCHEMA = "onkc.decision-statement/1"
NAMESPACE = "onkc-approval-v1"
SSH_KEYGEN = "/usr/bin/ssh-keygen"  # a fixed path: a program named ssh-keygen earlier on PATH could accept anything
DECISIONS = ("approved", "returned", "rejected")
FIELDS = {"schema", "repository", "pr", "head", "snapshot_digest", "decision", "steward", "decided_at"}
HEAD_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
TIME = "%Y-%m-%dT%H:%M:%SZ"
CLOCK_SLACK = _dt.timedelta(minutes=5)
BEGIN, END = "-----BEGIN SSH SIGNATURE-----", "-----END SSH SIGNATURE-----"
TOUCHED = 0x01


class DecisionError(ValueError):
    """The decision does not count. The message is the reason code."""


def statement(*, repository: str, pr: int, head: str, snapshot_digest: str, decision: str, steward: str,
              decided_at: str) -> dict:
    return {"schema": SCHEMA, "repository": repository, "pr": pr, "head": head, "snapshot_digest": snapshot_digest,
            "decision": decision, "steward": steward, "decided_at": decided_at}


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
                and HEX64_RE.fullmatch(st["snapshot_digest"]) and ID_RE.fullmatch(st["steward"]) and st["pr"] < 2**53)


def _strings(b: bytes, n: int) -> tuple[list[bytes], bytes]:
    out = []
    for _ in range(n):
        size = struct.unpack(">I", b[:4])[0]
        if len(b) < 4 + size:
            raise ValueError("short")
        out.append(b[4:4 + size])
        b = b[4 + size:]
    return out, b


def _open(signature: str) -> tuple[str, bool]:
    """The signature in one normal form, and its touch flag. ValueError if it is not a signature by a hardware key."""
    lines = signature.strip().splitlines()
    if len(lines) < 3 or lines[0] != BEGIN or lines[-1] != END:
        raise ValueError("armor")
    raw = base64.b64decode("".join(lines[1:-1]), validate=True)
    if raw[:10] != b"SSHSIG" + struct.pack(">I", 1):
        raise ValueError("header")
    fields, rest = _strings(raw[10:], 5)  # public key, namespace, reserved, hash, signature
    (kind, _), tail = _strings(fields[4], 2)
    if rest or not kind.startswith(b"sk-") or len(tail) != 5:  # flags, then a 4-byte counter
        raise ValueError("signature")
    text = base64.b64encode(raw).decode()
    body = [text[i:i + 70] for i in range(0, len(text), 70)]
    return "\n".join([BEGIN, *body, END, ""]), bool(tail[0] & TOUCHED)


def _verify(message: bytes, armored: str, who: str, keys: list[str]) -> bool:
    with tempfile.TemporaryDirectory(prefix="onkc-verify-") as tmp:
        allowed, sig = Path(tmp) / "allowed", Path(tmp) / "sig"
        allowed.write_text("".join(f'{who} namespaces="{NAMESPACE}" {k}\n' for k in keys), encoding="ascii")
        sig.write_text(armored, encoding="ascii")
        try:
            r = subprocess.run([SSH_KEYGEN, "-Y", "verify", "-f", str(allowed), "-I", who, "-n", NAMESPACE, "-s", str(sig)],
                               input=message, capture_output=True, timeout=30, env={"LC_ALL": "C"})
        except (OSError, subprocess.TimeoutExpired):
            raise DecisionError("cannot-check-signature")
    return r.returncode == 0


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
    who = people["stewards"].get(st["steward"])
    if who is None:
        raise DecisionError("not-a-steward")
    if st["repository"] not in who["repositories"]:
        raise DecisionError("not-a-steward-here")
    if decision_id(st) in people["withdrawn"]:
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
            **{k: st[k] for k in ("steward", "repository", "pr", "head", "decided_at")}}
