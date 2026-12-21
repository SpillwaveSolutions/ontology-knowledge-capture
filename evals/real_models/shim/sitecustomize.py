"""On PYTHONPATH during a real-model run only. Acts on the packaged scripts/onkc and nothing else.

1. Records the arguments the onkc core really received, for every host in the same way.
2. Runs it on the locked Python, because the package does not install its dependencies itself.
"""
import json
import os
import sys

_a = list(getattr(sys, "orig_argv", []))
_i = next((i for i, x in enumerate(_a) if x.endswith("/scripts/onkc") or x == "scripts/onkc"), None)
if _i is not None and os.environ.get("ONKC_TRACE") and not os.environ.get("ONKC_TRACED"):
    with open(os.environ["ONKC_TRACE"], "a", encoding="utf-8") as _f:
        _f.write(json.dumps({"root": os.path.realpath(_a[_i]), "argv": _a[_i + 1:], "cwd": os.getcwd()}) + "\n")
    os.environ["ONKC_TRACED"] = "1"
    os.execv(os.environ["ONKC_PYTHON"], [os.environ["ONKC_PYTHON"], *_a[_i:]])
