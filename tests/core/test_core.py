"""Ticket B: the semantic core passes E01-E04, E05a and E06-E09, plus unit checks."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from core.canon import digest, jcs  # noqa: E402
from core.okf import read_records, write_records  # noqa: E402
from core.pipeline import load_json, seal_revision  # noqa: E402
from core.resolve import compare  # noqa: E402
from core.sources import EvidenceScope  # noqa: E402

FIX = ROOT / "fixtures/enrollment/v1"
CON = ROOT / "contracts/rel-001/v1"


def test_conformance_core_offline():
    out = subprocess.run([str(ROOT / "scripts/conformance"), "core", "--offline"], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout[-4000:] + out.stderr
    assert "core: ok" in out.stdout


def test_jcs_matches_oracle_vectors():
    for v in load_json(FIX / "expected/jcs-vectors.json")["vectors"]:
        assert jcs(v["input"]) == v["canonical"], v["name"]
        assert digest(v["input"]) == v["sha256"]


def test_floats_are_refused():
    import pytest
    with pytest.raises(ValueError):
        jcs({"x": 1.5})


def test_records_round_trip_through_okf_markdown(tmp_path):
    scope = EvidenceScope.from_json(load_json(CON / "evidence-scope.json"))
    snap = seal_revision(FIX / "manifest.json", FIX / "review", FIX, scope)
    write_records(snap["manifest"]["records"], tmp_path)
    assert read_records(tmp_path) == snap["manifest"]["records"]
    assert "&id" not in "".join(p.read_text() for p in tmp_path.rglob("*.md"))


def test_compare_flags_duplicates():
    r = compare(["S1", "S1", "S2"], ["S1", "S2"])
    assert r["equal"] is False and r["missing"] == [] and r["duplicates"]["expected"] == 1


def test_cli_resolve_before_and_after_approval(tmp_path):
    onkc = str(ROOT / "scripts/onkc")
    common = ["--scope", str(CON / "evidence-scope.json"), "--fixture-root", str(FIX)]
    subprocess.run([onkc, "seal", "--manifest", str(FIX / "manifest.json"), "--review", str(FIX / "review"),
                    "--state", str(tmp_path / "s"), "--test-state", *common], check=True, capture_output=True)
    q = [onkc, "resolve", "--state", str(tmp_path / "s"), "--term", "enrolled", "--purpose", "annual-census",
         "--as-of", "2026-10-01"]
    before = json.loads(subprocess.run(q, check=True, capture_output=True, text=True).stdout)
    assert before["result"] == "no_match" and before["reason"] == "snapshot-not-approved"
    subprocess.run([onkc, "review", "--replay", str(CON / "review-replay.json"), "--roster",
                    str(CON / "steward-roster.json"), "--event", "ev-steward-approves-a", "--state", str(tmp_path / "s")],
                   check=True, capture_output=True)
    after = json.loads(subprocess.run(q, check=True, capture_output=True, text=True).stdout)
    assert after["result"] == "resolved" and after["members"] == ["S001"]
