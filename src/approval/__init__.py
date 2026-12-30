"""onkc approve."""
import signal
import sys
import threading
from contextlib import contextmanager

STOPS = (signal.SIGTERM, signal.SIGHUP)


def _stop(number, _frame):
    sys.exit(128 + number)


@contextmanager
def closing_when_stopped():
    """Let a signal that stops ONKC first close the window or prompt that is open, like Ctrl-C does. A signal that is ignored, as under nohup, stays ignored."""
    main = threading.current_thread() is threading.main_thread()
    before = {s: signal.signal(s, _stop) for s in STOPS if signal.getsignal(s) != signal.SIG_IGN} if main else {}
    try:
        yield
    finally:
        for s, old in before.items():
            signal.signal(s, old)
