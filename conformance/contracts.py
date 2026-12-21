"""`./scripts/conformance contracts`: verify the REL-001 contract v1 lock (ticket A).

Checks, each with a named failure code:

- lock inventory: every listed file exists with its SHA-256, and no unlisted file
  sits in the fixture or contract trees                     (inventory-drift, inventory-unlisted)
- manifests: path stays inside its root, no symlinks, revision equals the byte
  SHA-256, and the heading anchor resolves                  (path-escape, symlink, sha256-mismatch,
                                                              revision-mismatch, anchor-missing)
- evidence scope: every grant matches a manifest entry exactly, and the restricted
  record has no grant even though its manifest declares allow  (grant-orphan, denied-granted)
- identities: fixed ULIDs are well formed and unique        (ulid-invalid, ulid-duplicate)
- oracle separation: no runtime input path lies under an oracle-only path (oracle-leak)
- digests: snapshot vectors and JCS vectors recompute       (digest-mismatch, jcs-mismatch,
                                                              document-mismatch)
- roster recipe hashes recompute                            (roster-mismatch)
- expected graphs: blank-node free, and two independent parsers read the same
  canonical N-Quads                                         (blank-node, parser-disagree, tool-missing)
- offline cache, when ONKC_OFFLINE_CACHE is set             (cache-missing, cache-drift)
- negative vectors: a tampered byte, a missing anchor, a path escape and a
  self-declared permission each fail for their named reason, and the denied
  source is never opened                                     (negative-not-caught, denied-read)
- release gate (--release only): namespace decided and no open tool pins
                                                             (namespace-unapproved, pin-open)
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "contracts" / "rel-001" / "v1"
FIX = ROOT / "fixtures" / "enrollment" / "v1"
sys.path.insert(0, str(CONTRACT / "oracle"))
import jcs  # noqa: E402  (oracle copy, independent of src/)

ULID_RE = re.compile(r"^[0-9A-HJKMNP-TV-Z]{26}$")
ANCHOR_RE = re.compile(r"^#{1,6} .*\{#([a-z0-9-]+)\}\s*$")


class Failure(Exception):
    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"{code}: {detail}")
        self.code, self.detail = code, detail


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class Reader:
    """Byte reader that records every path it opens (used to prove zero denied reads)."""

    def __init__(self):
        self.opened: list[Path] = []

    def read(self, p: Path) -> bytes:
        self.opened.append(p.resolve())
        return p.read_bytes()


def grant_key(e: dict) -> str:
    return jcs.canonicalize({k: e[k] for k in ("family", "source_id", "root", "relative_path", "revision", "anchor")})


def verify_entry(entry: dict, fixture_root: Path, granted: set, reader: Reader) -> bytes:
    """Authorize first, then confine the path, then read and pin. Raises Failure."""
    if grant_key(entry) not in granted:
        raise Failure("not-granted", entry["entry_id"])
    root = (fixture_root / entry["root"]).resolve()
    rp = entry["relative_path"]
    if rp.startswith("/") or ".." in Path(rp).parts:
        raise Failure("path-escape", rp)
    p = fixture_root / entry["root"] / rp
    for parent in [p, *p.parents]:
        if parent == fixture_root:
            break
        if parent.is_symlink():
            raise Failure("symlink", rp)
    if root not in p.resolve().parents:
        raise Failure("path-escape", rp)
    if not p.is_file():
        raise Failure("missing-file", rp)
    data = reader.read(p)
    digest = sha256_bytes(data)
    if digest != entry["sha256"]:
        raise Failure("sha256-mismatch", rp)
    if entry["revision"] != entry["sha256"]:
        raise Failure("revision-mismatch", rp)
    found = [m.group(1) for ln in data.decode("utf-8").splitlines() if (m := ANCHOR_RE.match(ln))]
    if entry["anchor"] not in found:
        raise Failure("anchor-missing", f"{rp}#{entry['anchor']}")
    return data


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def check(release: bool = False, verbose: bool = True) -> list[tuple[str, str]]:
    failures: list[tuple[str, str]] = []
    passes: list[str] = []
    notes: list[str] = []

    def fail(code, detail=""):
        failures.append((code, detail))

    lock = load(CONTRACT / "lock.json")

    # 1. inventory
    listed = lock["inventory"]
    for path, digest in listed.items():
        p = ROOT / path
        if not p.is_file():
            fail("inventory-drift", f"missing {path}")
        elif sha256_bytes(p.read_bytes()) != digest:
            fail("inventory-drift", path)
    for base in (FIX, CONTRACT, ROOT / "offline"):
        for p in base.rglob("*"):
            if p.is_file() and p.name != "lock.json" and "__pycache__" not in p.parts:
                r = p.relative_to(ROOT).as_posix()
                if r not in listed:
                    fail("inventory-unlisted", r)
    passes.append(f"inventory: {len(listed)} files")

    # 2-3. manifests and scope
    scope = load(CONTRACT / "evidence-scope.json")
    granted = {grant_key(g) for g in scope["grants"]}
    manifests = {"a": FIX / "manifest.json", "b": FIX / "revisions" / "b" / "manifest.json",
                 "holdout": FIX / "holdout" / "manifest.json"}
    entry_keys = set()
    denied_id = lock["denied"]["entry_id"]
    for label, mp in manifests.items():
        m = load(mp)
        if m["schema_version"] != 1:
            fail("schema-version", label)
        for e in m["entries"]:
            entry_keys.add(grant_key(e))
            if e["entry_id"] == denied_id:
                if grant_key(e) in granted:
                    fail("denied-granted", label)
                if e.get("declared_permission") != "allow":
                    fail("negative-vector-missing", "denied entry must declare allow to test self-authorization")
                continue
            try:
                verify_entry(e, FIX, granted, Reader())
            except Failure as f:
                fail(f.code, f"{label}:{f.detail}")
    for g in scope["grants"]:
        if grant_key(g) not in entry_keys:
            fail("grant-orphan", g["relative_path"])
    passes.append("manifests a, b, holdout: pins, anchors and grants")

    # 4. identities
    ids = list(lock["symbols"].values())
    for s, u in lock["symbols"].items():
        if not ULID_RE.match(u):
            fail("ulid-invalid", s)
    if len(set(ids)) != len(ids):
        fail("ulid-duplicate")
    m_a = load(manifests["a"])
    if {s["id"] for s in m_a["subjects"]} - set(ids):
        fail("ulid-unknown-subject")
    passes.append(f"identities: {len(ids)} fixed ULIDs")

    # 5. oracle separation
    for r in lock["runtime_inputs"]:
        for o in lock["oracle_only"]:
            if r.startswith(o) or o.startswith(r):
                fail("oracle-leak", f"{r} overlaps {o}")

    # 6. digests
    for label in ("a", "b", "holdout"):
        snap = load(FIX / "expected" / f"snapshot-{label}.json")
        if jcs.digest(snap["manifest"]) != snap["digest"] or snap["digest"] != lock["digests"][label]:
            fail("digest-mismatch", label)
        doc_dir = {"a": FIX / "review", "b": FIX / "revisions" / "b" / "review",
                   "holdout": FIX / "holdout" / "review"}[label]
        for d in snap["manifest"]["documents"]:
            actual = sha256_bytes((doc_dir / Path(d["path"]).name).read_bytes())
            if actual != d["sha256"]:
                fail("document-mismatch", f"{label}:{d['path']}")
    for v in load(FIX / "expected" / "jcs-vectors.json")["vectors"]:
        if jcs.canonicalize(v["input"]) != v["canonical"] or jcs.digest(v["input"]) != v["sha256"]:
            fail("jcs-mismatch", v["name"])
    if len({lock["digests"][k] for k in lock["digests"]}) != len(lock["digests"]):
        fail("digest-collision", "revisions must have distinct digests")
    passes.append("digests: snapshot a, b, holdout and JCS vectors")

    # 7. roster
    def ids_for(kind):
        if kind == "expected":
            return [f"S{n:05d}" for n in range(1, 32001)]
        if kind == "observed":
            return [f"S{n:05d}" for n in range(1, 32000)] + ["S32001"]
        return list(reversed(ids_for("expected")))
    for kind, h in lock["roster_sha256"].items():
        if sha256_bytes(("\n".join(ids_for(kind)) + "\n").encode()) != h:
            fail("roster-mismatch", kind)
    exp_ids, obs_ids = set(ids_for("expected")), set(ids_for("observed"))
    if (len(exp_ids), len(obs_ids)) != (32000, 32000) or sorted(exp_ids - obs_ids) != ["S32000"] \
            or sorted(obs_ids - exp_ids) != ["S32001"]:
        fail("roster-mismatch", "swap pair")
    passes.append("roster recipe: 32,000 per side, one swap")

    # 8. graphs
    try:
        import pyoxigraph
        import rdflib
    except ImportError as e:  # pragma: no cover
        fail("tool-missing", str(e))
    else:
        for name in ("ontology", "declarations", "shapes"):
            p = FIX / "expected" / "graphs" / f"{name}.nq"
            text = p.read_text(encoding="utf-8")
            if re.search(r"(^|\s)_:", text):
                fail("blank-node", name)
            ds = rdflib.Dataset()
            ds.parse(p, format="nquads")
            a = sorted(canon_rdflib(q) for q in ds.quads((None, None, None, None)))
            store = pyoxigraph.Store()
            store.load(path=str(p), format=pyoxigraph.RdfFormat.N_QUADS)
            b = sorted(canon_ox(q) for q in store)
            if a != b:
                fail("parser-disagree", name)
            if "".join(x + "\n" for x in a) != text:
                fail("graph-not-canonical", name)
        passes.append("expected graphs: blank-node free, rdflib = Oxigraph = file bytes")

    # 9. offline cache
    cache = os.environ.get("ONKC_OFFLINE_CACHE")
    if cache:
        inv = ROOT / "offline" / "cache-inventory.sha256"
        for line in inv.read_text().splitlines():
            h, name = line.split("  ", 1)
            p = Path(cache) / name
            if not p.is_file():
                fail("cache-missing", name)
            elif sha256_bytes(p.read_bytes()) != h:
                fail("cache-drift", name)
        passes.append(f"offline cache verified at {cache}")
    else:
        notes.append("ONKC_OFFLINE_CACHE not set: cache inventory not checked")

    # 10. negative vectors
    for code, detail in negative_vectors(m_a, granted, denied_id):
        fail(code, detail)
    passes.append("negative vectors: tamper, missing anchor, path escape, self-declared allow")

    # 11. release gate
    if lock["namespace"]["status"] != "decided":
        msg = f"namespace {lock['namespace']['literal']} is a placeholder (Q-011)"
        (fail if release else notes.append)(*(("namespace-unapproved", msg) if release else (msg,)))
    open_pins = [k for k, v in lock["tools"].items() if isinstance(v, dict) and v.get("status") == "open"]
    open_pins += [f"hosts.{h}" for h, v in lock["tools"]["hosts"].items() if v.get("status") == "open"]
    for pin in open_pins:
        if release:
            fail("pin-open", pin)
        else:
            notes.append(f"open pin: {pin}")

    if verbose:
        for p in passes:
            print(f"pass  {p}")
        for n in notes:
            print(f"note  {n}")
        for code, detail in failures:
            print(f"FAIL  {code}  {detail}")
    return failures


def canon_term(kind: str, value: str, lang: str | None = None, dt: str | None = None) -> str:
    if kind == "iri":
        return f"<{value}>"
    if kind == "bnode":
        return f"_:{value}"
    s = value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r")
    if lang:
        return f'"{s}"@{lang.lower()}'
    if dt and dt != "http://www.w3.org/2001/XMLSchema#string":
        return f'"{s}"^^<{dt}>'
    return f'"{s}"'


def canon_rdflib(q) -> str:
    import rdflib
    s, p, o, g = q

    def t(x):
        if isinstance(x, rdflib.URIRef):
            return canon_term("iri", str(x))
        if isinstance(x, rdflib.BNode):
            return canon_term("bnode", str(x))
        return canon_term("lit", str(x), x.language, str(x.datatype) if x.datatype else None)

    graph = "" if g is None or str(g) == "urn:x-rdflib:default" else " " + t(g)
    return f"{t(s)} {t(p)} {t(o)}{graph} ."


def canon_ox(q) -> str:
    import pyoxigraph as ox

    def t(x):
        if isinstance(x, ox.NamedNode):
            return canon_term("iri", x.value)
        if isinstance(x, ox.BlankNode):
            return canon_term("bnode", x.value)
        return canon_term("lit", x.value, x.language, x.datatype.value if x.datatype else None)

    graph = "" if isinstance(q.graph_name, ox.DefaultGraph) else " " + t(q.graph_name)
    return f"{t(q.subject)} {t(q.predicate)} {t(q.object)}{graph} ."


def negative_vectors(manifest: dict, granted: set, denied_id: str) -> list[tuple[str, str]]:
    import shutil
    import tempfile

    out = []
    with tempfile.TemporaryDirectory() as tmp:
        fx = Path(tmp) / "v1"
        shutil.copytree(FIX, fx)
        entries = {e["entry_id"]: e for e in manifest["entries"]}

        def expect(code, entry, root=fx, label=""):
            reader = Reader()
            try:
                verify_entry(entry, root, granted, reader)
            except Failure as f:
                if f.code != code:
                    out.append(("negative-not-caught", f"{label}: wanted {code}, got {f.code}"))
                return reader
            out.append(("negative-not-caught", f"{label}: wanted {code}, passed"))
            return reader

        # tampered byte: flip one byte in an allowed source, keep the manifest pin
        src = fx / "sources" / "dekc" / "tables" / "registration.md"
        data = bytearray(src.read_bytes())
        data[-2] ^= 0x01
        src.write_bytes(bytes(data))
        expect("sha256-mismatch", entries["registration-grain"], label="tampered byte")
        shutil.copy2(FIX / "sources" / "dekc" / "tables" / "registration.md", src)

        # missing anchor: the manifest asks for an anchor the file does not have.
        # The grant must match exactly, so build a granted set that includes this request.
        e = copy.deepcopy(entries["census-rule"])
        e["anchor"] = "census-rule-v0"
        g2 = set(granted) | {grant_key(e)}
        r = Reader()
        try:
            verify_entry(e, fx, g2, r)
            out.append(("negative-not-caught", "missing anchor: passed"))
        except Failure as f:
            if f.code != "anchor-missing":
                out.append(("negative-not-caught", f"missing anchor: got {f.code}"))

        # path escape: a relative path that climbs out of the source root
        e = copy.deepcopy(entries["census-rule"])
        e["relative_path"] = "../../../../contracts/rel-001/v1/evidence-scope.json"
        g3 = set(granted) | {grant_key(e)}
        r = Reader()
        try:
            verify_entry(e, fx, g3, r)
            out.append(("negative-not-caught", "path escape: passed"))
        except Failure as f:
            if f.code != "path-escape" or r.opened:
                out.append(("negative-not-caught", f"path escape: got {f.code}, reads {len(r.opened)}"))

        # self-declared permission: the denied record says allow, the scope has no grant
        denied = entries[denied_id]
        assert denied.get("declared_permission") == "allow"
        r = expect("not-granted", denied, label="self-declared allow")
        denied_path = (fx / denied["root"] / denied["relative_path"]).resolve()
        if denied_path in r.opened:
            out.append(("denied-read", denied["relative_path"]))
    return out


def main(argv: list[str]) -> int:
    release = "--release" in argv
    failures = check(release=release)
    print(f"contracts: {'FAIL' if failures else 'ok'} ({len(failures)} failures){' [release gate]' if release else ''}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
