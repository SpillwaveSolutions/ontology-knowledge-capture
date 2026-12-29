"""The window that asks the steward. Only a click on Approve approves: Cancel is the default button, and every failure,
a closed window and no answer count as Cancel."""
from __future__ import annotations

import subprocess
import sys

OSASCRIPT = "/usr/bin/osascript"
OPEN = "/usr/bin/open"
WAIT = 600  # seconds
# The text comes in as an argument, so nothing in it can act as a script.
SCRIPT = f'''on run argv
  set r to display dialog (item 1 of argv) with title "ONKC approval" buttons {{"Cancel", "Return for changes", "Approve"}} ¬
    default button "Cancel" cancel button "Cancel" with icon caution giving up after {WAIT}
  if gave up of r then return "gave up"
  return button returned of r
end run'''
ANSWERS = {"Approve": "approved", "Return for changes": "returned"}


def available() -> bool:
    return sys.platform == "darwin"


def ask(text: str) -> str | None:
    """"approved", "returned", or None if the steward did not decide."""
    try:
        r = subprocess.run([OSASCRIPT, "-e", SCRIPT, text], capture_output=True, text=True, timeout=WAIT + 30, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired, UnicodeDecodeError):
        return None
    return ANSWERS.get(r.stdout.strip()) if r.returncode == 0 else None


def show(url: str) -> None:
    """Open the review document in the browser. The steward can also open it from the pull request, so a failure is no error."""
    try:
        subprocess.run([OPEN, url], capture_output=True, timeout=30, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        pass
