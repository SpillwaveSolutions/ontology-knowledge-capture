import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from core.pipeline import load_json, seal_revision  # noqa: E402
from core.sources import EvidenceScope  # noqa: E402
from exports.export import ExportRefused, export  # noqa: E402
from exports.mapping import FILES, build_graphs, load_profile, title_of  # noqa: E402
from exports.terms import canonical  # noqa: E402
from views.render import render  # noqa: E402

FIX = ROOT / "fixtures" / "enrollment" / "v1"
CON = ROOT / "contracts" / "rel-001" / "v1"
GRAPHS = {"ontology.ttl": "ontology", "declarations.ttl": "declarations", "shapes.ttl": "shapes"}


@pytest.fixture(scope="module")
def snap():
    scope = EvidenceScope.from_json(load_json(CON / "evidence-scope.json"))
    return seal_revision(FIX / "manifest.json", FIX / "review", FIX, scope)


@pytest.fixture(scope="module")
def prof():
    return load_profile(CON / "profiles.json")


def test_render_matches_reviewed_bytes(snap):
    assert render(snap["manifest"]["records"]).encode() == (FIX / "review" / "ontology.md").read_bytes()


def test_graphs_match_locked_canonical(snap, prof):
    doc = {"review/ontology.md": (FIX / "review" / "ontology.md").read_bytes()}
    g = build_graphs(snap["manifest"], snap["digest"], title_of(doc), prof)
    for f in FILES:
        assert canonical(g[f]) == (FIX / "expected" / "graphs" / f"{GRAPHS[f]}.nq").read_text()


def test_unapproved_export_delivers_nothing(snap, prof, tmp_path):
    with pytest.raises(ExportRefused) as e:
        export(snap, False, tmp_path / "out", prof)
    assert e.value.code == "refuse:not-approved"
    assert not (tmp_path / "out").exists()


def test_export_is_deterministic_and_faithful(snap, prof, tmp_path):
    s1 = export(snap, True, tmp_path / "a", prof)
    s2 = export(snap, True, tmp_path / "b", prof)
    assert s1 == s2
    fid = load_json(FIX / "expected" / "fidelity.json")
    got = {r["rule"]: r["members"] for r in s1["fidelity"]["rules"]}
    assert got[fid["census"]["rule"]] == fid["census"]["members"]
    assert got[fid["advising"]["rule"]] == fid["advising"]["members"]
    r = json.loads((tmp_path / "a" / "receipts" / "shapes.ttl.json").read_text())
    assert {x["outcome"] for x in r["constructs"]} <= {"preserved", "transformed", "lost"}
