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


def write_new(path: Path, data: bytes) -> bool:
    """Create the file and its folder. Never replace a file or link that holds something else."""
    if path.is_symlink() and not path.exists():
        return False
    path = path.resolve()  # the path that core.trust.inside checked
    if path.exists():
        return path.is_file() and path.read_bytes() == data
    path.parent.mkdir(parents=True, exist_ok=True)
    f = open(path, "xb")
    try:
        with f:
            f.write(data)
    except BaseException as e:
        path.unlink()  # a partial file would block the next render
        if isinstance(e, OSError) and not e.filename:
            e.filename = str(path)  # a failed write does not name its file
        raise
    return True


def main(argv=None) -> int:
    from core.canon import NumberError
    from core.ingest import InvalidClaims, ManifestError, NoEvidence
    from core.members import InvalidRowDate
    from core.pipeline import JsonError
    from core.snapshot import DispositionError
    from core.trust import ScopeError
    try:
        return _main(sys.argv[1:] if argv is None else argv)
    except ScopeError as e:
        _print(e.report())
        return 2
    except JsonError as e:
        _print({"envelope": "onkc.error/1", "error": "invalid-json", "file": e.file, "reason": e.reason, **e.detail,
                "note": "Nothing was sealed, approved or recorded. The file must hold one JSON object, no object may use a key twice, and each part must have the fields that "
                        "ONKC reads. A disposition must have no others. Correct the file."})
        return 2
    except NumberError as e:
        _print({"envelope": "onkc.error/1", "error": "unsupported-number", "reason": str(e),
                "note": "Nothing was approved or sealed. A number that the digest covers must be a whole number between -2^53 and 2^53, without these two. minCount and maxCount must be numbers. Another value can be text."})
        return 2
    except ManifestError as e:
        _print({"envelope": "onkc.error/1", "error": "invalid-manifest", "reason": str(e), **({"where": e.where} if e.where else {}),
                "note": "Nothing was written. `where` names the part with the problem: a position counted from 0, or a source and its section. ONKC reads manifest versions 1 and 2. Only `prepare` writes version 2, with the list of refused sources. "
                        "If that list was changed by hand, make the folder again with `prepare`."})
        return 2
    except InvalidClaims as e:
        _print({"envelope": "onkc.error/1", "error": "invalid-claims", "refusals": e.refusals,
                "note": "The manifest has a claim that cannot be used, so nothing was written. An allowedStatus value must be "
                        "a list of text, a transition needs from, to and event, a link to a record needs its id, a date must "
                        "be YYYY-MM-DD, a value must have only the fields that the review document shows, a record id must be used once and hold only "
                        "letters, digits, - and _, a record must have a kind that ONKC knows, `replaces` must link two rules without a loop, "
                        "and every predicate must be a known one. Correct the claim, or remove it on purpose."})
        return 2
    except DispositionError as e:
        _print({"envelope": "onkc.error/1", "error": "disposition-mismatch", "reason": str(e), "refusals": getattr(e, "refusals", []),
                "note": "The dispositions do not match the conflicts in this evidence, so nothing was written. "
                        "The reviewer must look at the conflicts again."})
        return 2
    except NoEvidence as e:
        _print({"envelope": "onkc.error/1", "error": "no-evidence", "refusals": e.refusals,
                "note": "No claim was admitted, so there is nothing to review and nothing was written. "
                        "Check that the source list grants the sources and that the manifest has claims."})
        return 2
    except InvalidRowDate as e:
        _print({"envelope": "onkc.error/1", "error": "invalid-row-date", "value": str(e),
                "note": "A row that this request needs has a value that is not a valid YYYY-MM-DD date, so there is no list for it. "
                        "The source needs a correction, a new revision and a new review."})
        return 2


def _main(argv) -> int:
    if not argv or argv[0] not in ("render", "export", "verify-export", "approve"):
        from core.cli import main as core_main
        return core_main(argv)
    ap = argparse.ArgumentParser(prog="onkc")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("render", help="render candidate review Markdown from a revision")
    p.add_argument("--manifest", required=True)
    p.add_argument("--scope", help="the project's own source list, onkc/evidence-scope.json. ONKC finds it without this option and refuses any other")
    p.add_argument("--fixture-root", required=True)
    p.add_argument("--dispositions", help="reviewer dispositions.json")
    p.add_argument("--out", required=True, help="where to write ontology.md")
    p = sub.add_parser("export", help="export an approved version to Turtle, OWL and SHACL with receipts")
    p.add_argument("--state", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--digest", help="a specific approved digest; never falls back")
    p.add_argument("--profiles", default=str(DEFAULT_PROFILES))
    p.add_argument("--project", help="a folder in the Git repository with the approval records, if the state folder is outside it")
    p = sub.add_parser("verify-export", help="check an export from someone else")
    p.add_argument("--export", required=True, help="the export folder")
    p.add_argument("--public-key", help="for a signed approval: the steward's public key file. Get it from the steward, not from the export")
    p.add_argument("--profiles", default=str(DEFAULT_PROFILES))
    p = sub.add_parser("approve", help="ask the steward to approve the revision in a pull request, in a window and with Touch ID")
    p.add_argument("--repository", required=True, help="owner/name on GitHub")
    p.add_argument("--pr", required=True, type=int)
    p.add_argument("--path", required=True, help="the folder in the repository with manifest.json and review/, or .")
    p.add_argument("--scope", help="the project's own source list, onkc/evidence-scope.json. ONKC finds it without this option and refuses any other")
    p.add_argument("--fixture-root", required=True, help="the local folder with the evidence")
    p.add_argument("--state", required=True)
    p.add_argument("--steward", required=True, help="the steward's id on the steward list")
    p.add_argument("--key", required=True, help="the file that ssh-keygen wrote for the steward's key")
    a = ap.parse_args(argv)
    if a.cmd == "render":
        from core.ingest import check_reviewable, ingest
        from core.pipeline import given_dispositions, load_json, records_for
        from core.trust import inside, load_scope
        from views.render import render
        if inside(Path(a.out), Path(a.fixture_root).resolve(strict=True)):
            _print({"envelope": "onkc.error/1", "error": "output-inside-evidence", "out": a.out,
                    "note": "The evidence folder is input only. Write the review document outside it."})
            return 2
        scope, source = load_scope(a.scope, Path(a.fixture_root))
        cand = ingest(load_json(Path(a.manifest)), Path(a.fixture_root), scope)
        check_reviewable(cand)
        disp = given_dispositions(load_json(Path(a.dispositions)), a.dispositions) if a.dispositions else []
        if not write_new(Path(a.out), render(records_for(cand, disp)).encode()):
            _print({"envelope": "onkc.error/1", "error": "output-exists", "out": a.out,
                    "note": "This path already holds something else, and render never replaces it. "
                            "Choose a new path, or ask the user to move the old file."})
            return 2
        _print({"envelope": "onkc.rendered/1", "out": a.out, "approved": False, "refusals": cand["refusals"]}
               | ({"scope_source": source} if source else {}))
        return 0
    if a.cmd == "approve":
        from approval.command import approve
        code, out = approve(a)
        _print(out)
        return code
    if a.cmd == "verify-export":
        from exports.mapping import load_profile
        from exports.verify import verify_export
        r = verify_export(Path(a.export), Path(a.public_key) if a.public_key else None, load_profile(Path(a.profiles)))
        _print(r)
        return 0 if r["verdict"] == "ok" else 4
    from core.store import Store
    from exports.export import ExportRefused, export_from_store
    from exports.mapping import load_profile
    try:
        s = export_from_store(Store(Path(a.state), project=a.project), Path(a.out), load_profile(Path(a.profiles)), a.digest)
    except ExportRefused as e:
        gaps = e.detail if e.code in ("refuse:incomplete", "refuse:not-approved") else {}
        _print({"envelope": "onkc.export/1", "verdict": e.code, "delivered": False, **gaps})
        return 4
    _print(s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
