#!/usr/bin/env python3
"""Install a local ONKC package into a folder and verify it. No network.

    pack/install.py dist/onkc-0.1.0.tgz <dest>

Refuses a member path that escapes <dest>, a link, or any file whose SHA-256
differs from PACKAGE-MANIFEST.json. Prints the installed root.
"""
from __future__ import annotations

import hashlib
import json
import sys
import tarfile
from pathlib import Path


def install(tgz: Path, dest: Path) -> Path:
    dest = dest.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(tgz, "r:gz") as tar:
        for m in tar.getmembers():
            if not m.isfile():
                raise SystemExit(f"refused non-file member {m.name}")
            if not (dest / m.name).resolve().is_relative_to(dest):
                raise SystemExit(f"refused escaping member {m.name}")
        tar.extractall(dest, filter="data")
    roots = {Path(m).parts[0] for m in tarfile.open(tgz, "r:gz").getnames()}
    if len(roots) != 1:
        raise SystemExit("package must have one root folder")
    root = dest / roots.pop()
    man = json.loads((root / "PACKAGE-MANIFEST.json").read_text())
    for rel, sha in man["files"].items():
        if hashlib.sha256((root / rel).read_bytes()).hexdigest() != sha:
            raise SystemExit(f"digest mismatch {rel}")
    present = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()} - {"PACKAGE-MANIFEST.json"}
    if present != set(man["files"]):
        raise SystemExit("installed files differ from the manifest")
    return root


if __name__ == "__main__":
    print(install(Path(sys.argv[1]), Path(sys.argv[2])))
