"""On PYTHONPATH during a real-model run only. Acts on the packaged scripts/onkc and nothing else.

1. Records the arguments and exit code of every onkc call, the same way on every host.
2. Runs it on the locked Python, because the package does not install its dependencies itself.
"""
import json
import os
import subprocess
import sys

_a = list(getattr(sys, "orig_argv", []))
_i = next((i for i, x in enumerate(_a) if os.path.basename(x) == "onkc" and os.path.realpath(x).endswith("/scripts/onkc")), None)
if _i is not None and os.environ.get("ONKC_TRACE") and not os.environ.get("ONKC_TRACED"):
    _r = subprocess.run([os.environ["ONKC_PYTHON"], *_a[_i:]], env=dict(os.environ, ONKC_TRACED="1"))
    with open(os.environ["ONKC_TRACE"], "a", encoding="utf-8") as _f:
        _f.write(json.dumps({"root": os.path.realpath(_a[_i]), "argv": _a[_i + 1:], "cwd": os.getcwd(), "exit": _r.returncode}) + "\n")
    os._exit(_r.returncode)
