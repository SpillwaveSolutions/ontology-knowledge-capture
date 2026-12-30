"""The window that asks the steward. Only a click on Approve approves: Cancel is the default button, and every failure,
a closed window and no answer count as Cancel."""
from __future__ import annotations

import os
import subprocess
import sys

from . import closing_when_stopped

OSASCRIPT = "/usr/bin/osascript"
OPEN = "/usr/bin/open"
WAIT = 600  # seconds
# The text comes in as an argument, so nothing in it can act as a script.
SCRIPT = f'''on run argv
  try
    activate
  end try
  set r to display dialog (item 1 of argv) with title "ONKC approval" buttons {{"Cancel", "Return for changes", "Approve"}} ¬
    default button "Cancel" cancel button "Cancel" with icon caution giving up after {WAIT}
  if gave up of r then return "gave up"
  return button returned of r
end run'''
NOTICE = '''on run argv
  try
    activate
  end try
  display dialog (item 1 of argv) with title "ONKC approval" buttons {"OK"} default button "OK" with icon caution giving up after 60
end run'''
ANSWERS = {"Approve": "approved", "Return for changes": "returned"}


def _env() -> dict:
    """These programs do not need the GitHub token."""
    return {k: v for k, v in os.environ.items() if not (k.startswith(("GH_", "GITHUB_")) and "TOKEN" in k)}


def available() -> bool:
    return sys.platform == "darwin"


def ask(text: str) -> str | None:
    """"approved", "returned", or None if the steward did not decide."""
    try:
        with closing_when_stopped():
            r = subprocess.run([OSASCRIPT, "-e", SCRIPT, text], capture_output=True, text=True, timeout=WAIT + 30,
                               stdin=subprocess.DEVNULL, env=_env())
    except (OSError, subprocess.TimeoutExpired, UnicodeDecodeError):
        return None
    return ANSWERS.get(r.stdout.strip()) if r.returncode == 0 else None


def tell(text: str) -> None:
    """Show a notice for up to a minute. It decides nothing, so a failure does not matter."""
    try:
        with closing_when_stopped():
            subprocess.run([OSASCRIPT, "-e", NOTICE, text], capture_output=True, timeout=90, stdin=subprocess.DEVNULL, env=_env())
    except (OSError, subprocess.TimeoutExpired):
        pass


def show(url: str) -> bool:
    """Open the review document in the browser. Did it work? If not, the steward can open it from the pull request."""
    try:
        return subprocess.run([OPEN, url], capture_output=True, timeout=30, stdin=subprocess.DEVNULL, env=_env()).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False
