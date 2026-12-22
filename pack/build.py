#!/usr/bin/env python3
"""Build one versioned, installable local package: dist/onkc-<version>.tgz.

The package holds the single semantic core (src/), the three thin host entry
points (.claude-plugin, .codex-plugin, .grok-plugin) and the export profile.
Bytes are reproducible: sorted members, fixed mtime/owner/mode, gzip mtime 0.
PACKAGE-MANIFEST.json lists every file's SHA-256 and the package digest.
"""
from __future__ import annotations

import gzip
import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INCLUDE = ["plugin.json", ".claude-plugin", ".codex-plugin", ".grok-plugin", "skills", "commands",
           "scripts/onkc", "src", "contracts/rel-001/v1/profiles.json", "README.md", "LICENSE", "requirements.txt"]
HOST_MANIFESTS = [".claude-plugin/plugin.json", ".claude-plugin/marketplace.json", ".codex-plugin/plugin.json",
                  ".grok-plugin/marketplace.json"]


def version() -> str:
    return json.loads((ROOT / "plugin.json").read_text())["version"]


def host_versions() -> dict:
    out = {}
    for m in HOST_MANIFESTS:
        d = json.loads((ROOT / m).read_text())
        out[m] = d.get("version") or d["plugins"][0]["version"]
        for p in d.get("plugins", []):
            out[m + "#" + p["name"]] = p["version"]
    return out


def files() -> list[Path]:
    out = []
    for inc in INCLUDE:
        p = ROOT / inc
        cands = [p] if p.is_file() else sorted(x for x in p.rglob("*") if x.is_file())
        out += [x for x in cands if "__pycache__" not in x.parts and x.suffix != ".pyc"]
    return sorted(set(out))


def manifest(fs: list[Path]) -> dict:
    entries = {str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest() for f in fs}
    body = json.dumps(entries, sort_keys=True, separators=(",", ":")).encode()
    return {"schema": "onkc.package/1", "name": "ontology-knowledge-capture", "version": version(),
            "core": "src/", "hosts": ["claude-code", "codex", "grok-build"],
            "files": entries, "package_digest": hashlib.sha256(body).hexdigest()}


def build(out_dir: Path) -> Path:
    v = version()
    bad = {k: x for k, x in host_versions().items() if x != v}
    if bad:
        raise SystemExit(f"host manifest versions differ from plugin.json {v}: {bad}")
    fs = files()
    man = manifest(fs)
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.PAX_FORMAT) as tar:
        members = [(f"onkc-{v}/{f.relative_to(ROOT)}", f.read_bytes(), f.stat().st_mode & 0o111) for f in fs]
        members.append((f"onkc-{v}/PACKAGE-MANIFEST.json",
                        (json.dumps(man, indent=2, sort_keys=True) + "\n").encode(), 0))
        for name, data, x in sorted(members):
            ti = tarfile.TarInfo(name)
            ti.size, ti.mtime, ti.uid, ti.gid, ti.uname, ti.gname = len(data), 0, 0, 0, "", ""
            ti.mode = 0o755 if x else 0o644
            tar.addfile(ti, io.BytesIO(data))
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / f"onkc-{v}.tgz"
    with open(dest, "wb") as fh, gzip.GzipFile(fileobj=fh, mode="wb", mtime=0, filename="") as gz:
        gz.write(raw.getvalue())
    return dest


if __name__ == "__main__":
    p = build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist")
    print(json.dumps({"package": str(p), "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                      "version": version()}))
