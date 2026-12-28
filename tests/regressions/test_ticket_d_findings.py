"""Regressions for the independent ticket D review of A to C (findings 1 to 8)."""
import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from conformance import outputs as O  # noqa: E402
from core.ingest import ingest  # noqa: E402
from core.pipeline import load_json  # noqa: E402
from core.resolve import resolve  # noqa: E402
from core.review import ReviewSource, decide  # noqa: E402
from core.snapshot import build_records, seal  # noqa: E402
from core.store import Store, StoreError  # noqa: E402
from exports.export import ExportRefused, export  # noqa: E402
from exports.terms import SH, IRI, Lit  # noqa: E402
from views.render import render  # noqa: E402

F, CON = O.FIX, O.CON
LOCK = load_json(CON / "lock.json")["symbols"]
XD = "http://www.w3.org/2001/XMLSchema#date"


@pytest.fixture(scope="module")
def snap():
    return O.sealed("a")


@pytest.fixture(scope="module")
def prof():
    return O.prof()


def _sub(files, pred, new):
    return lambda g: {f: [(s, q, new(o)) if f in files and pred(s, q, o) else (s, q, o) for s, q, o in ts]
                      for f, ts in g.items()}


ALL = ("ontology.ttl", "declarations.ttl", "shapes.ttl")


def _export_code(snap, prof, tmp_path, mut):
    out = tmp_path / "out"
    try:
        export(snap, True, out, prof, mutate=mut)
        code = "ok"
    except ExportRefused as e:
        code = e.code
    assert not out.exists() or code == "ok"
    return code


def test_1_changed_period_fails(snap, prof, tmp_path):
    adv = prof.iri(LOCK["ADVISING"])
    def mut(files):
        return _sub(files, lambda s, q, o: s.startswith(adv) and q == prof.vocab + "validTo",
                    lambda o: Lit("2099-12-31", XD))
    # changed in every file: no file keeps the approved period, so the transfer is refused
    assert _export_code(snap, prof, tmp_path / "a", mut(ALL)) == "refuse:period"
    # changed in one file while another keeps it: fidelity still fails
    assert _export_code(snap, prof, tmp_path / "b", mut(ALL[2:])) == "fail:period"


def test_2_changed_or_extra_purpose_fails(snap, prof, tmp_path):
    adv = prof.iri(LOCK["ADVISING"])
    mut = _sub(ALL[:1], lambda s, q, o: s.startswith(adv) and q == prof.vocab + "purpose", lambda o: Lit("annual-census"))
    assert _export_code(snap, prof, tmp_path / "a", mut) == "fail:purpose"
    extra = lambda g: {**g, "ontology.ttl": g["ontology.ttl"] + [(adv, IRI(prof.vocab + "purpose"),  # noqa: E731
                                                                  Lit("annual-census"))]}
    assert _export_code(snap, prof, tmp_path / "b", extra) == "fail:purpose"


def test_3_widened_shape_pattern_fails(snap, prof, tmp_path):
    adv = prof.iri(LOCK["ADVISING"])
    mut = _sub(ALL[2:], lambda s, q, o: s.startswith(adv) and q == SH + "pattern",
               lambda o: Lit("^(registered|on-leave|withdrawn)$"))
    assert _export_code(snap, prof, tmp_path, mut) == "fail:status-set"


def _state(tmp_path, snap):
    store = Store(tmp_path / "state", test=True)
    store.put({k: snap[k] for k in ("envelope", "digest", "manifest", "blocked", "rows")})
    replay = load_json(CON / "review-replay.json")
    ev = next(e for e in replay["events"] if e["event_id"] == "ev-steward-approves-a")
    store.record(decide(ev, ReviewSource(replay), load_json(CON / "steward-roster.json"), snap["digest"]))
    return store, replay, ev


def test_4_edited_rows_fail_closed(snap, tmp_path):
    store, _, _ = _state(tmp_path, snap)
    p = store.root / "snapshots" / f"{snap['digest']}.json"
    j = json.loads(p.read_text())
    j["rows"]["registration-rows"]["rows"].append(
        {"registration_id": "R9", "student_id": "S999", "status": "registered", "effective_date": "2026-10-01"})
    p.write_text(json.dumps(j))
    with pytest.raises(StoreError, match="rows-not-bound"):
        store.read_approved(snap["digest"])


def test_5_dismissed_review_withdraws_approval(snap, tmp_path):
    store, replay, ev = _state(tmp_path, snap)
    assert store.is_approved(snap["digest"])
    dis = copy.deepcopy(ev)
    dis["event_id"], dis["state"] = "dis", "dismissed"
    replay["events"].append(dis)
    store.record(decide(dis, ReviewSource(replay), load_json(CON / "steward-roster.json"), snap["digest"]))
    assert not store.is_approved(snap["digest"])
    with pytest.raises(StoreError):
        store.read_approved(snap["digest"])


def test_6_blocked_snapshot_cannot_be_approved_or_exported(prof, tmp_path):
    cand = ingest(load_json(F / "manifest.json"), F, O.scope())
    recs = build_records(cand, [])
    doc = render(recs)
    assert "UNRESOLVED" in doc
    sn = seal(cand, recs, O.scope(), {"review/ontology.md": doc.encode()})
    assert sn["blocked"]
    replay = load_json(CON / "review-replay.json")
    ev = next(e for e in replay["events"] if e["event_id"] == "ev-steward-approves-a")
    rec = decide(ev, ReviewSource(replay), load_json(CON / "steward-roster.json"),
                 replay["pull_requests"][0]["digest_by_head"][ev["reviewed_head"]], blocked=True)
    assert rec["outcome"] == "refused:blocked-conflict"
    with pytest.raises(ExportRefused) as e:
        export(sn, True, tmp_path / "out", prof)
    assert e.value.code == "refuse:blocked-conflict" and not (tmp_path / "out").exists()
    store = Store(tmp_path / "st", test=True)
    store.put({k: sn[k] for k in ("envelope", "digest", "manifest", "blocked", "rows")})
    store.record({**rec, "outcome": "approved", "snapshot_digest": sn["digest"]})
    with pytest.raises(StoreError, match="snapshot-blocked"):
        store.read_approved(sn["digest"])


def test_7_rows_count_only_once_effective(snap):
    rows = snap["rows"]["registration-rows"]["rows"]
    early = resolve(snap, "enrolled", "advising-outreach", "2026-09-01", approved=True, rows=rows)
    on = resolve(snap, "enrolled", "advising-outreach", "2026-10-01", approved=True, rows=rows)
    assert early["result"] == "resolved" and early["members"] == []
    assert on["members"] == ["S001", "S002"]


def test_8_unknown_event_and_invalid_date(snap, tmp_path):
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "onkc"), "review", "--replay",
                        str(CON / "review-replay.json"), "--roster", str(CON / "steward-roster.json"),
                        "--event", "nope", "--state", str(tmp_path / "s")], capture_output=True, text=True)
    assert r.returncode == 2 and json.loads(r.stdout)["error"] == "unknown-event"
    bad = resolve(snap, "enrolled", "annual-census", "bogus", approved=True)
    assert (bad["result"], bad["reason"]) == ("clarify", "invalid-as-of")
    with pytest.raises(StoreError, match="invalid-digest"):
        Store(tmp_path / "s2").get("../../x")
