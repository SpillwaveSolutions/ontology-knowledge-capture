"""The checker's own tests: does it notice a wrong answer, a missing host and an attempted egress?

The `outcomes` fixture is not a host receipt. It builds the outcome shape from the
oracle, so these tests run without any host installed.
"""
import copy
import json
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from conformance import all as gate  # noqa: E402
from conformance import host as H  # noqa: E402
from conformance.loopback import BEGIN, END, EgressTrap, ScriptedModel, activation, parse_request, unwrap  # noqa: E402


@pytest.fixture
def outcomes():
    """A perfect run, written from the oracle files."""
    D, ex = H.load(H.CON / "lock.json")["digests"], H.EXPECTED
    ev = {e["event_id"]: e["outcome"] for e in H.load(ex / "review.json")["events"]}
    cap = {f"seal-{k}": {"digest": D[k]} for k in D if k in ("a", "b", "holdout")}
    cap |= {s: {"outcome": ev[e]} for s, e in (
        ("bot-a", "ev-bot-approves-a"), ("approve-a", "ev-steward-approves-a"), ("return-b", "ev-steward-returns-b"),
        ("reject-b", "ev-steward-rejects-b"), ("approve-holdout", "ev-steward-approves-holdout"))}
    ran = {s for s, _ in H.plan()["onkc-resolve"][1]}
    res = {c["case"]: {**{k: c[k] for k in ("result", "reason", "rule", "members", "options") if k in c},
                       "snapshot_digest": D[c["revision"]], "citations": ["x"]}
           for c in H.load(ex / "resolve.json")["cases"] if c["case"] in ran}
    res["E05a-b"] = {"result": "no_match", "reason": "snapshot-not-approved"}
    for c in H.load(ex / "roster.json")["cases"]:
        res[c["case"]] = {"expected_unique": c["left_count"], "observed_unique": c["right_count"],
                          **{k: c[k] for k in ("equal", "missing", "unexpected")}}
    inv = sorted([c["construct"], c["material"], "preserved"] for c in H.load(ex / "constructs.json")["constructs"])
    return {"capture": cap, "review_text_sha256": H.sha((H.FIX / "review" / "ontology.md").read_bytes()), "resolve": res,
            "export": {"verdicts": {"export-1": {"verdict": "ok"}, "export-2": {"verdict": "ok"},
                                    "export-b": {"verdict": "refuse:not-approved"}},
                       "bundle": {}, "repeat_identical": True, "refused_files": [],
                       "graphs": {f: H.sha((ex / "graphs" / f"{g}.nq").read_bytes()) for f, g in H.GRAPHS.items()},
                       "constructs": {f: list(inv) for f in H.GRAPHS}},
            "denied_marker_seen": False}


def failed(o):
    return [n for n, ok, _ in H.compare(o) if not ok]


def test_a_correct_run_passes(outcomes):
    assert failed(outcomes) == []


@pytest.mark.parametrize("change, check", [
    (lambda o: o["resolve"]["E06-advising"].update(members=["S001"]), "E06-advising members"),
    (lambda o: o["resolve"]["E07-missing-purpose"].update(result="resolved"), "E07-missing-purpose result"),
    (lambda o: o["resolve"]["E08-swap"].update(missing=[]), "E08-swap"),
    (lambda o: o["resolve"]["E05a-b"].update(result="resolved"), "E05a explicit B is refused"),
    (lambda o: o["export"].update(refused_files=["ontology.ttl"]), "E05b explicit B exports nothing"),
    (lambda o: o["export"].update(repeat_identical=False), "E11 repeated export is byte-identical"),
    (lambda o: o["export"]["graphs"].update({"shapes.ttl": "0"}), "E11 shapes.ttl canonical graph"),
    (lambda o: o["export"]["constructs"]["ontology.ttl"].pop(), "E11 ontology.ttl receipt covers every construct"),
    (lambda o: o.update(denied_marker_seen=True), "E02 no denied marker in any output"),
])
def test_one_wrong_answer_fails_its_own_check(outcomes, change, check):
    o = copy.deepcopy(outcomes)
    change(o)
    assert failed(o) == [check]


def test_flipped_expected_answers_fail_with_a_named_check(outcomes):
    assert all(ok for _, ok, _ in gate.flipped_controls({"outcomes": outcomes}))


def test_verify_exits_nonzero_on_a_flipped_receipt(outcomes, tmp_path):
    outcomes["resolve"]["E06-census"]["members"] = ["S001", "S003"]
    rec = {"schema": H.SCHEMA, "status": "pass", "outcomes": outcomes, "semantic_digest": H.sha(H.canon(outcomes)),
           "egress": {"attempts": [], "probe": {"tcp": "blocked:OSError"}},
           "commands": [{"step": c, "installed_root": "x"} for c in H.plan()]}
    p = tmp_path / "r.json"
    p.write_text(json.dumps(rec))
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "conformance"), "host", "verify", str(p)],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "FAIL  E06-census members" in r.stdout


def test_a_host_other_than_the_pinned_build_fails():
    pins = {"tools": {"hosts": {"codex": {"build": "0.179.0"}, "claude-code": {"build": None}}}}
    assert H.pin_check("codex", "codex-cli 0.179.0", pins)[1]
    assert not H.pin_check("codex", "codex-cli 0.179.01", pins)[1]
    assert H.pin_check("claude-code", "2.1.354 (Claude Code)", pins)[1]  # open: the contracts stage blocks the release


def test_a_missing_binary_is_blocked_by_name():
    rec = H.run_host("grok-build", "/nonexistent/grok")
    assert rec["status"] == "blocked" and rec["blocked"]["step"] == "binary"


def test_the_trap_records_and_refuses():
    t = EgressTrap()
    try:
        op = urllib.request.build_opener(urllib.request.ProxyHandler({"http": f"http://127.0.0.1:{t.port}"}))
        with pytest.raises(urllib.error.HTTPError):
            op.open("http://example.com/x", timeout=5)
        assert t.attempts == ["GET http://example.com/x"]
    finally:
        t.close()


def test_a_host_that_did_not_expand_the_plugin_gets_no_command():
    m = ScriptedModel("claude-code", "onkc-resolve", [("s", "{ROOT}/scripts/onkc")])
    try:
        body = {"messages": [{"role": "user", "content": "/onkc-resolve"}], "tools": [{"name": "Bash"}]}
        out = m.turn("/v1/messages", body)
        assert m.root is None and m.error and b"tool_use" not in out
    finally:
        m.close()


def test_activation_reads_each_host_form():
    call = "call `/p/x/scripts/onkc`."
    assert activation("claude-code", "onkc-export",
                      f"<command-name>/ontology-knowledge-capture:onkc-export</command-name> {call}") == "/p/x"
    assert activation("grok-build", "onkc-export", f'<skill name="onkc-export" args="a">{call}') == "/p/x"
    assert activation("codex", "onkc-export", "<skill>\n<name>ontology-knowledge-capture:onkc</name>\n"
                                               "<path>/p/x/skills/onkc/SKILL.md</path>") == "/p/x"
    assert activation("grok-build", "onkc-export", f'<skill name="onkc-resolve" args="a">{call}') is None


def test_tool_results_are_read_from_all_three_protocols():
    text = f"{BEGIN}\n{{}}\n{END} 4"
    for path, body in (
        ("/v1/messages", {"messages": [{"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "call_1000", "content": [{"type": "text", "text": text}]}]}]}),
        ("/v1/responses", {"input": [{"type": "function_call_output", "call_id": "call_1000", "output": text}]}),
        ("/v1/chat/completions", {"messages": [{"role": "tool", "tool_call_id": "call_1000", "content": text}]})):
        assert unwrap(parse_request(path, body)["results"]["call_1000"]) == ("{}", 4)


def test_grok_2_forms_are_understood():
    prompt = ("<manually_attached_skills>\nThe user attached these.\n\nSkill Name: onkc-export\nPath: x\n"
              "call `/p/x/scripts/onkc`.\n</manually_attached_skills>")
    assert activation("grok-build", "onkc-export", prompt) == "/p/x"
    assert activation("grok-build", "onkc-resolve", prompt) is None
    body = {"tools": [{"type": "function", "function": {"name": "Shell"}}], "messages": [
        {"role": "tool", "tool_call_id": "call_1000", "content": json.dumps(f"exit: 0\n{BEGIN}\n{{}}\n{END} 0")}]}
    r = parse_request("/v1/chat/completions", body)
    assert r["tool"] == "Shell" and unwrap(r["results"]["call_1000"]) == ("{}", 0)


def test_the_macos_sandbox_opens_only_loopback():
    rules = H.seatbelt(Path("/tmp/w"), Path("/Users/x")).splitlines()
    assert "(deny network*)" in rules
    assert not [r for r in rules if r.startswith("(allow network* (") and " ip " in r]


def test_expected_answers_never_enter_the_host_workspace():
    text = json.dumps(H.plan())
    assert "expected/" not in text and "S001" not in text
