"""Ask the key for one signature. macOS then shows the Touch ID prompt."""
from __future__ import annotations

import os
import signal
import subprocess
from pathlib import Path

from core import signed

PROVIDER = "/usr/lib/ssh-keychain.dylib"  # the part of macOS that lets ssh-keygen use a key behind Touch ID
WAIT = 120  # seconds


class NoSignature(RuntimeError):
    pass


def sign(message: bytes, key: Path) -> str:
    """The signature of the message. It goes to ssh-keygen without a file, so that nobody can change it on the way."""
    env = {k: os.environ[k] for k in ("HOME", "USER", "LOGNAME", "TMPDIR") if k in os.environ}
    # No SSH agent, and no question on the terminal: a request for a PIN fails, and then there is no signature.
    env |= {"LC_ALL": "C", "SSH_ASKPASS": "/usr/bin/false", "SSH_ASKPASS_REQUIRE": "force"}
    try:
        p = subprocess.Popen([signed.SSH_KEYGEN, "-w", PROVIDER, "-Y", "sign", "-n", signed.NAMESPACE, "-f", str(key)],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, start_new_session=True)
    except OSError:
        raise NoSignature("no-signature")
    try:
        out, _ = p.communicate(message, timeout=WAIT)
    except subprocess.TimeoutExpired:
        # A helper program holds the prompt open, so stop the whole group.
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        raise NoSignature("no-signature")
    if p.returncode != 0:
        raise NoSignature("no-signature")
    return out.decode("ascii", "replace")
