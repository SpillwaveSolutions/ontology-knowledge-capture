"""Ask the key for one signature. macOS then shows the Touch ID prompt."""
from __future__ import annotations

import base64
import os
import signal
import stat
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


class TimedOut(NoSignature):
    """Nobody touched the sensor in time. The prompt belongs to macOS and can stay on the screen, but nothing waits for it."""


class BadKey(RuntimeError):
    """ssh-keygen could not use this key file. The message is the error code."""


def _read(path: Path) -> tuple[int, bytes]:
    """The mode and content of a file. A named pipe must not make it wait."""
    with open(os.open(path, os.O_RDONLY | os.O_NONBLOCK), "rb") as f:
        mode = os.fstat(f.fileno()).st_mode
        if not stat.S_ISREG(mode):
            raise ValueError("not a file")
        return mode, f.read(20_000)


def public(key: Path) -> str:
    """The public key inside the key file, as on the steward list. It is the one that signs, whatever the .pub file says."""
    try:
        mode, data = _read(key)
        lines = data.decode("ascii").split("\n")
        raw = base64.b64decode("".join(x for x in lines if not x.startswith("-----")), validate=True)
        if not raw.startswith(MAGIC):
            raise ValueError("not a key file")
        (cipher, _, _), rest = strings(raw[len(MAGIC):], 3)
        (blob, private), tail = strings(rest[4:], 2)  # after the number of keys
        if rest[:4] != struct.pack(">I", 1) or not private or tail:
            raise ValueError("not a complete key file")
        out = public_key(f"{KEY_TYPE} {base64.b64encode(blob).decode()}")
    except (OSError, ValueError, struct.error):
        raise BadKey("no-key")
    if cipher != b"none":
        raise BadKey("key-has-a-passphrase")
    if mode & 0o077:
        raise BadKey("key-file-not-private")
    beside = Path(f"{key}.pub")  # ssh-keygen would believe it
    try:
        if beside.exists() and public_key(_read(beside)[1].decode("utf-8")) != out:
            raise ValueError("another key")
    except (OSError, ValueError):
        raise BadKey("another-key-in-the-pub-file")
    return out


STOPS = (signal.SIGTERM, signal.SIGHUP)


def _stop(number, _frame):
    sys.exit(128 + number)


def sign(message: bytes, key: Path) -> str:
    """The signature of the message. It goes to ssh-keygen without a file, so that nobody can change it on the way."""
    env = {k: os.environ[k] for k in ("HOME", "USER", "LOGNAME", "TMPDIR") if k in os.environ}
    # No SSH agent, and no question on the terminal: a request for a PIN fails, and then there is no signature.
    env |= {"LC_ALL": "C", "SSH_ASKPASS": "/usr/bin/false", "SSH_ASKPASS_REQUIRE": "force"}
    main = threading.current_thread() is threading.main_thread()
    before = {s: signal.signal(s, _stop) for s in STOPS} if main else {}
    try:
        return _run(message, key, env)
    finally:
        for s, old in before.items():
            signal.signal(s, old)


def _run(message: bytes, key: Path, env: dict) -> str:
    try:
        p = subprocess.Popen([signed.SSH_KEYGEN, "-w", PROVIDER, "-Y", "sign", "-n", signed.NAMESPACE, "-f", str(key)],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, start_new_session=True)
    except OSError:
        raise NoSignature("no-signature")
    try:
        out, _ = p.communicate(message, timeout=WAIT)
    except BaseException as e:  # the time is over, or somebody stops ONKC
        # Stop the helper programs too. The prompt itself belongs to macOS and can stay open.
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        if isinstance(e, subprocess.TimeoutExpired):
            raise TimedOut("prompt-timed-out")
        raise
    if p.returncode != 0:
        raise NoSignature("no-signature")
    return out.decode("ascii", "replace")
