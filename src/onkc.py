"""onkc: one semantic core with review rendering and approved exports.

`render` and `export` belong to the outputs layer; every other command is the
semantic core (src/core/cli.py).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROFILES = ROOT / "contracts" / "rel-001" / "v1" / "profiles.json"


def _print(obj) -> None:
    json.dump(obj, sys.stdout, indent=2, ensure_ascii=False, sort_keys=True)
    sys.stdout.write("\n")


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in ("render", "export"):
        from core.cli import main as core_main
        return core_main(argv)
    ap = argparse.ArgumentParser(prog="onkc")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("render", help="render candidate review Markdown from a revision")
    p.add_argument("--manifest", required=True)
    p.add_argument("--scope", required=True)
    p.add_argument("--fixture-root", required=True)
    p.add_argument("--dispositions", help="reviewer dispositions.json")
    p.add_argument("--out", required=True, help="where to write ontology.md")
    p = sub.add_parser("export", help="export an approved version to Turtle, OWL and SHACL with receipts")
    p.add_argument("--state", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--digest", help="a specific approved digest; never falls back")
    p.add_argument("--profiles", default=str(DEFAULT_PROFILES))
    a = ap.parse_args(argv)
    if a.cmd == "render":
        from core.ingest import ingest
        from core.pipeline import load_json
        from core.snapshot import build_records
        from core.sources import EvidenceScope
        from views.render import render
        if Path(a.out).resolve().is_relative_to(Path(a.fixture_root).resolve()):
            _print({"envelope": "onkc.error/1", "error": "output-inside-evidence", "out": a.out,
                    "note": "The evidence folder is input only. Write the review document outside it."})
            return 2
        cand = ingest(load_json(Path(a.manifest)), Path(a.fixture_root),
                      EvidenceScope.from_json(load_json(Path(a.scope))))
        disp = load_json(Path(a.dispositions))["dispositions"] if a.dispositions else []
        Path(a.out).write_text(render(build_records(cand, disp)), encoding="utf-8")
        _print({"envelope": "onkc.rendered/1", "out": a.out, "approved": False})
        return 0
    from core.store import Store
    from exports.export import ExportRefused, export_from_store
    from exports.mapping import load_profile
    try:
        s = export_from_store(Store(Path(a.state)), Path(a.out), load_profile(Path(a.profiles)), a.digest)
    except ExportRefused as e:
        _print({"envelope": "onkc.export/1", "verdict": e.code, "delivered": False})
        return 4
    _print(s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
