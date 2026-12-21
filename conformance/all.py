"""`./scripts/conformance all`: the REL-001 release gate (ticket D).

Runs contracts (with --release), core and outputs, then the three native hosts,
and joins their evidence: every E01-E12 case seen, one commit, lock and package
across hosts, equal semantic digests and export bytes, an independent Protégé
receipt for the exported declarations, and two flipped-answer controls that
must fail with a named check. Writes receipts/rel-001/<commit>/summary.json.

Exit 0 = pass, 1 = a failure, 3 = blocked (nothing failed, evidence is missing).

    all [--offline] [--codex-bin P] [--claude-bin P] [--grok-bin P] [--reuse-receipts]
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import host as H

BINS = {"codex": "codex_bin", "claude-code": "claude_bin", "grok-build": "grok_bin"}
CASES = [f"E{n:02d}" for n in range(1, 13) if n != 5] + ["E05a", "E05b"]
OK, FAIL, BLOCKED = "pass", "fail", "blocked"


def stage(name: str, *args: str) -> dict:
    r = subprocess.run([sys.executable, str(H.ROOT / "scripts" / "conformance"), name, "--offline", *args],
                       capture_output=True, text=True, cwd=H.ROOT)
    return {"command": " ".join(["./scripts/conformance", name, "--offline", *args]), "exit": r.returncode,
            "output": (r.stdout + r.stderr).strip().splitlines()}


def flipped_controls(rec: dict) -> list:
    """Change one expected member, then one expected graph. Each must fail exactly its own check."""
    out = []
    for name, want in (("member", "E06-advising members"), ("graph", "E11 ontology.ttl canonical graph")):
        with tempfile.TemporaryDirectory() as t:
            exp = Path(t) / "expected"
            shutil.copytree(H.EXPECTED, exp)
            if name == "member":
                d = H.load(exp / "resolve.json")
                next(c for c in d["cases"] if c["case"] == "E06-advising")["members"][-1] = "S003"
                (exp / "resolve.json").write_text(json.dumps(d))
            else:
                g = exp / "graphs" / "ontology.nq"
                lines = g.read_text().splitlines(keepends=True)
                g.write_text("".join(lines[1:]))
            failed = [n for n, ok, _ in H.compare(rec["outcomes"], exp) if not ok]
            out.append((f"control: a flipped expected {name} fails only '{want}'", failed == [want], str(failed)))
    return out


def editor(recs: dict) -> tuple[str, str]:
    """The independent editor receipt for the exact declarations.ttl the hosts exported."""
    shas = {r["outcomes"]["export"]["bundle"].get("declarations.ttl") for r in recs.values() if "outcomes" in r}
    if len(shas) != 1:
        return BLOCKED, "no single declarations.ttl to witness"
    s = shas.pop()
    p = H.ROOT / "evidence" / "protege" / f"{s}.json"
    if not p.exists():
        return BLOCKED, f"no editor receipt at evidence/protege/{s}.json"
    e = H.load(p)
    want = {t["label"] for t in declared(H.EXPECTED / "graphs" / "declarations.nq")}
    seen = {*e.get("classes", []), *e.get("object_properties", []), *e.get("data_properties", [])}
    pin = H.load(H.CON / "lock.json")["tools"]["owl_editor"]["version"]
    problems = [m for ok, m in (
        (e.get("declarations_sha256") == s, "digest differs"), (e.get("offline") is True, "not offline"),
        (str(e.get("protege_version", "")).startswith("5.6."), "not Protégé 5.6"),
        (pin.endswith("x") or e.get("protege_version") == pin, f"version differs from the pin {pin}"),
        (seen == want, f"entities {sorted(seen)} are not {sorted(want)}")) if not ok]
    return (FAIL, "; ".join(problems)) if problems else (OK, str(p.relative_to(H.ROOT)))


def declared(nq: Path) -> list[dict]:
    text = nq.read_text(encoding="utf-8")
    typed = dict(re.findall(r"<([^>]+)> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> "
                            r"<http://www.w3.org/2002/07/owl#(Class|ObjectProperty|DatatypeProperty)>", text))
    labels = dict(re.findall(r'<([^>]+)> <http://www.w3.org/2000/01/rdf-schema#label> "([^"]+)"', text))
    return [{"iri": i, "kind": k, "label": labels[i]} for i, k in typed.items()]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="conformance all")
    ap.add_argument("--offline", action="store_true", help="always on; accepted for a uniform command line")
    for b in BINS.values():
        ap.add_argument("--" + b.replace("_", "-"))
    ap.add_argument("--reuse-receipts", action="store_true",
                    help="re-verify the hosts' receipts for this commit instead of running the hosts again")
    ap.add_argument("--receipts", type=Path, default=H.ROOT / "receipts" / "rel-001")
    a = ap.parse_args(argv)
    if H.dirty():
        print("blocked  commit or remove these changes first:\n" + H.dirty())
        return 3
    bind = H.binding()
    where = a.receipts / bind["implementation_commit"]

    def host_stage(h):
        b = getattr(a, BINS[h])
        cmd = [sys.executable, str(H.ROOT / "scripts" / "conformance"), "host", h, "--offline", "--receipts",
               str(a.receipts), *(["--binary", b] if b else [])]
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=H.ROOT)
        return {"command": f"./scripts/conformance host {h} --offline", "exit": r.returncode,
                "output": (r.stdout + r.stderr).strip().splitlines()}

    with ThreadPoolExecutor(3) as ex:
        fs = {"contracts": ex.submit(stage, "contracts", "--release"), "core": ex.submit(stage, "core"),
              "outputs": ex.submit(stage, "outputs")}
        stages = {k: f.result() for k, f in fs.items()}
        if not a.reuse_receipts:
            stages |= {f"host {h}": r for h, r in zip(H.HOSTS, ex.map(host_stage, H.HOSTS))}

    items: list[tuple[str, str, str]] = []  # (check, status, detail)
    for k, s in stages.items():
        bad = [x for x in s["output"] if x.startswith(("FAIL", "PENDING"))]
        st = OK if s["exit"] == 0 else BLOCKED if s["exit"] == 3 else FAIL
        if k == "contracts" and bad and all(re.match(r"FAIL\s+(namespace-unapproved|pin-open)", x) for x in bad):
            st = BLOCKED  # an open owner decision or pin is missing evidence, not a wrong answer
        items.append((f"stage {k}", st, " | ".join(bad)[:400] or s["output"][-1]))

    recs = {}
    for h in H.HOSTS:
        p = where / f"{h}.json"
        if not p.exists():
            items.append((f"receipt {h}", BLOCKED, "no receipt for this commit"))
            continue
        recs[h] = r = H.load(p)
        if r["status"] == BLOCKED:
            items.append((f"receipt {h}", BLOCKED, f"{r['blocked']['step']}: {r['blocked']['detail']}"[:400]))
            continue
        bad = [f"{n} {d}" for n, ok, d in H.verify(r) if not ok]
        items.append((f"receipt {h}", FAIL if bad else OK, " | ".join(bad)[:400]))

    done = {h: r for h, r in recs.items() if "outcomes" in r}
    if len(done) == len(H.HOSTS):
        same = lambda name, f: items.append((name, OK if len({json.dumps(f(r), sort_keys=True) for r in done.values()})
                                             == 1 else FAIL, ""))
        for f in ("implementation_commit", "lock_sha256", "fixture_manifest_sha256"):
            items.append((f"hosts bind to this {f}", OK if all(r[f] == bind[f] for r in done.values()) else FAIL, ""))
        same("hosts installed the same package", lambda r: r["package"])
        same("hosts agree on every semantic outcome", lambda r: r["outcomes"])
        same("hosts exported the same bytes", lambda r: r["outcomes"]["export"]["bundle"])
        items += [(n, OK if ok else FAIL, "" if ok else d) for n, ok, d in flipped_controls(next(iter(done.values())))]
    else:
        items.append(("parity across three hosts", BLOCKED, f"outcomes from {sorted(done) or 'no host'}"))
    items.append(("editor receipt", *editor(recs)))

    text = "\n".join(x for s in stages.values() for x in s["output"] if x.startswith("pass"))
    text += "\n".join("pass  " + c["check"] for r in done.values() for c in r.get("checks", []) if c["ok"])
    seen = {c for c in CASES if re.search(rf"^pass  {c}\b", text, re.M)}
    if all(s == OK for n, s, _ in items if n.startswith(("receipt", "hosts"))) and len(done) == 3:
        seen.add("E12")
    items.append(("cases E01 to E12, with E05a and E05b, all observed", OK if seen == set(CASES) else BLOCKED,
                  "" if seen == set(CASES) else f"not observed: {sorted(set(CASES) - seen)}"))

    statuses = {s for _, s, _ in items}
    verdict = FAIL if FAIL in statuses else BLOCKED if BLOCKED in statuses else OK
    where.mkdir(parents=True, exist_ok=True)
    summary = {"schema": "onkc.conformance-summary/1", "verdict": verdict, **bind,
               "receipts": {h: {"path": f"{h}.json", "sha256": H.sha((where / f"{h}.json").read_bytes()), "status": r["status"],
                                "host_version": r.get("install", {}).get("host_version"),
                                "semantic_digest": r.get("semantic_digest")} for h, r in recs.items()},
               "stages": {k: {"command": s["command"], "exit": s["exit"], "last_line": s["output"][-1]} for k, s in stages.items()},
               "checks": [{"check": n, "status": s, **({"detail": d} if d else {})} for n, s, d in items]}
    (where / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    for n, s, d in items:
        print(f"{s:8}{n}" + (f"  [{d}]" if d and s != OK else ""))
    print(f"all: {verdict}  ({where / 'summary.json'})")
    return {OK: 0, FAIL: 1, BLOCKED: 3}[verdict]
