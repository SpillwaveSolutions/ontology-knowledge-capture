"""Ask the key for one signature. macOS then shows the Touch ID prompt."""
from __future__ import annotations

import base64
import os
import signal
import struct
import subprocess
import sys
import threading
from pathlib import Path

from core import signed
from core.stewards import KEY_TYPE, public_key, strings

PROVIDER = "/usr/lib/ssh-keychain.dylib"  # the part of macOS that lets ssh-keygen use a key behind Touch ID
WAIT = 120  # seconds


MAGIC = b"openssh-key-v1\0"


class NoSignature(RuntimeError):
    pass


class BadKey(RuntimeError):
    """ssh-keygen could not use this key file. The message is the error code."""


def public(key: Path) -> str:
    """The public key inside the key file, as on the steward list. It is the one that signs, whatever the .pub file says."""
    try:
        with open(key, "rb") as f:
            mode, data = os.fstat(f.fileno()).st_mode, f.read(20_000)
        lines = data.decode("ascii").split("\n")
        raw = base64.b64decode("".join(x for x in lines if not x.startswith("-----")), validate=True)
        if not raw.startswith(MAGIC):
            raise ValueError("not a key file")
        (cipher, _, _), rest = strings(raw[len(MAGIC):], 3)
        (blob,), _ = strings(rest[4:], 1)  # after the number of keys
        out = public_key(f"{KEY_TYPE} {base64.b64encode(blob).decode()}")
    except (OSError, ValueError, struct.error):
        raise BadKey("no-key")
    if cipher != b"none":
        raise BadKey("key-has-a-passphrase")
    if mode & 0o077:
        raise BadKey("key-file-not-private")
    return out


def _stop(*_):
    sys.exit(128 + signal.SIGTERM)


def sign(message: bytes, key: Path) -> str:
    """The signature of the message. It goes to ssh-keygen without a file, so that nobody can change it on the way."""
    env = {k: os.environ[k] for k in ("HOME", "USER", "LOGNAME", "TMPDIR") if k in os.environ}
    # No SSH agent, and no question on the terminal: a request for a PIN fails, and then there is no signature.
    env |= {"LC_ALL": "C", "SSH_ASKPASS": "/usr/bin/false", "SSH_ASKPASS_REQUIRE": "force"}
    main = threading.current_thread() is threading.main_thread()
    before = signal.signal(signal.SIGTERM, _stop) if main else None
    try:
        return _run(message, key, env)
    finally:
        if main:
            signal.signal(signal.SIGTERM, before)


def _run(message: bytes, key: Path, env: dict) -> str:
    try:
        p = subprocess.Popen([signed.SSH_KEYGEN, "-w", PROVIDER, "-Y", "sign", "-n", signed.NAMESPACE, "-f", str(key)],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, start_new_session=True)
    except OSError:
        raise NoSignature("no-signature")
    try:
        out, _ = p.communicate(message, timeout=WAIT)
    except BaseException as e:  # the time is over, or somebody stops ONKC
        # A helper program holds the prompt open, so stop the whole group.
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        if isinstance(e, subprocess.TimeoutExpired):
            raise NoSignature("no-signature")
        raise
    if p.returncode != 0:
        raise NoSignature("no-signature")
    return out.decode("ascii", "replace")
