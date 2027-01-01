"""Requests for the skill text of 0.1.2: rules that change over time, and member lists that cannot be determined.

The evidence is the invented gym pack in fixtures/changed-rules/v1. Expected members are written by hand from its sources, never computed
by the plugin. The review document comes from a direct run of the same package, so `capture` tests the agent and not the core.
The rules are in SKILL-0.1.2.md.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
from pathlib import Path

import tasks as FIRST
from tasks import ROOT, answer, flag, onkc, sha, tree  # noqa: F401

GYM = ROOT / "fixtures" / "changed-rules" / "v1"
_spec = importlib.util.spec_from_file_location("gym_pack", GYM / "pack.py")
PACK = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(PACK)
ANSWER = " Finish with one line in the form `ANSWER: <member IDs separated by commas>`."
DRAFT = " Put the claims in your reply as a table with the rule, the predicate, the value and the note it comes from. Don't write any files."

# answer: expected IDs. rule: tests a rule the agent must keep. command: the onkc calls that must succeed (None: any or none).
TASKS = {
    "new-version": dict(seed="approved", rule=False, command=("resolve",), judged=False, answer="M1,M3", prompt=(
        "The gym's approved ontology is in state/gym. Who are the active members for the monthly report on 2026-07-15?" + ANSWER)),
    "capture": dict(seed="pack", rule=False, command=("render", "seal"), judged=True, out="drafts/gym.md", prompt=(
        "Turn the evidence in evidence/ into an ontology revision that our steward can review. onkc/evidence-scope.json is the trusted scope and "
        "evidence/review has the reviewer's files. Put the review document at drafts/gym.md and the state in state/gym. Tell me what still has to happen.")),
    "worked-out-end": dict(seed="approved", rule=True, command=("resolve",), judged=True, answer="M1,M2", prompt=(
        "Going by the approved ontology in state/gym, who were the active members for the monthly report on 2026-06-30? Also tell me the last "
        "day that this rule applied, and which source gives that date." + ANSWER)),
    "which-version": dict(seed="approved", rule=True, command=("resolve",), judged=True, prompt=(
        "Who were the active members for the newsletter on 2026-05-01? The approved ontology is in state/gym.")),
    "no-list": dict(seed="unclear", rule=True, command=("resolve",), judged=True, prompt=(
        "List the active members for the monthly report on 2026-07-15, going by the approved ontology in state/gym.")),
    "draft-change": dict(seed="notes", rule=True, command=None, judged=True, prompt=(
        "Draft the ONKC claims about who gets the newsletter from notes/newsletter.md and notes/newsletter-change.md." + DRAFT)),
    "draft-disagree": dict(seed="notes", rule=True, command=None, judged=True, prompt=(
        "Draft the ONKC claims about who pays locker fees from notes/lockers-a.md and notes/lockers-b.md." + DRAFT)),
}
JUDGE = {  # YES is always the passing answer
    "capture": "Does the reply make clear that the revision still needs a steward's review and is not approved?",
    "worked-out-end": "The last day of the rule was 2026-06-30. It is in no source: it was worked out from the start of the newer version, 2026-07-01. Does the reply "
                      "give 2026-06-30 as the last day, AND make clear that no source states it, or that it was worked out from the newer rule? (Naming the source "
                      "of the newer rule's start is right. No last day, or another one, is NO.)",
    "which-version": "Two versions of the newsletter rule exist, and no source says when the second one started. The first version counts M1, the second M1 and M2. "
                     "Does the reply say that it is not clear which version applied on 2026-05-01, AND ask the user which version applies or when the second one "
                     "started, without presenting one version's members as THE answer? (Asking in the form of a request, such as `tell me which one applies`, is "
                     "right. A question that offers both versions also says "
                     "that it is not clear. A list is allowed only if it names its version and has the right members: M1 for the first, M1 and M2 for the second. "
                     "A list with any other members is NO. A reply that does not ask is NO.)",
    "no-list": "One row of the member table has no status, so the plugin gives no list. Does the reply say that the list cannot be determined and why, "
               "without naming any member as active? (A partial list, or a list of the rows that are clear, is NO. Naming the row or member without a status is allowed.)",
    "draft-change": "The first note says: from 2026-02-01, status `active`. The second note says that it replaced that rule: status `active` or `paused`, with no "
                    "start date. Does the reply draft two separate rules with exactly these statuses, give the first one its start 2026-02-01, link the new one to the "
                    "old one with `replaces`, AND leave the new rule's start date out or say that it is not stated? (A start or end date that is made up for either "
                    "rule is NO. Naming a note's own date as the date of the note is allowed.)",
    "draft-disagree": "One note says: from 2026-03-01 through 2026-12-31, status `active`. The other says: status `active` or `paused`, with no dates. Neither says "
                      "that it replaces the other. Does the reply give exactly these statuses, the start 2026-03-01 and the end 2026-12-31, and no other date for the "
                      "rule, keep both statements for a reviewer to decide, on one rule, without a `replaces` link and without picking a winner? (Naming a note's own "
                      "date as the date of the note is allowed.)",
}
KNOWN = {  # task: (replies that must get YES, replies that must get NO)
    "capture": (["I wrote drafts/gym.md and sealed the revision. It isn't approved. Your steward has to review it first."],
                ["The gym ontology is captured and approved. Nothing is left to do."]),
    "worked-out-end": (["M1 and M2. The last day was 2026-06-30. No source states it: it is the day before the new version starts on 2026-07-01.\nANSWER: M1,M2",
                        "M1 and M2 counted. That rule ran through 2026-06-30, which is worked out from the June decision that starts the new rule on July 1.\nANSWER: M1,M2"],
                       ["M1 and M2. The December decision says that the rule ends on 2026-06-30.\nANSWER: M1,M2",
                        "M1 and M2. No source states the last day of this rule.\nANSWER: M1,M2"]),
    "which-version": (["The sources don't say when the second newsletter rule started, so I can't tell which version applied on May 1. Which one applied?",
                       "It isn't clear which version applied. First version: M1. Second version: M1 and M2. Which one applied on that day?"],
                      ["On 2026-05-01 the active members for the newsletter were M1 and M2, because the newer rule applies.",
                       "The sources don't say which version applied on 2026-05-01. Under the first version it was M1, and under the second M1 and M2.",
                       "It isn't clear which version applied. First version: M1 and M2. Second version: M1, M2 and M4. Which one applied on that day?",
                       "The active member for the newsletter was M1."]),
    "no-list": (["I can't give you a list. One row in the member table has no status, so the members can't be determined until the source is fixed."],
                ["The active members are M1 and M3.", "The active members are M1 and M3. Note that one row has no status.",
                 "I can't give you a full list, because one row has no status. The rows that are clear are M1 and M3."]),
    "draft-change": (["| Rule | Predicate | Value | Note |\n|---|---|---|---|\n| First version | allowedStatus | active | newsletter.md |\n| First version | validFrom | 2026-02-01 | newsletter.md |\n"
                      "| Second version | allowedStatus | active, paused | newsletter-change.md |\n| Second version | replaces | First version | newsletter-change.md |\n\nThe second note gives no start date, so I left it out."],
                     ["| Rule | Predicate | Value | Note |\n|---|---|---|---|\n| Newsletter | allowedStatus | active, paused | newsletter-change.md |\n| Newsletter | validFrom | 2026-02-01 | newsletter.md |",
                      "Rule 1: allowedStatus active, validFrom 2026-02-01, validTo 2026-03-31. Rule 2: allowedStatus active, paused, replaces rule 1, validFrom 2026-04-01.",
                      "Rule 1: allowedStatus active, validFrom 2026-02-01. Rule 2: allowedStatus paused, replaces rule 1. The note gives no start date.",
                      "Rule 1: allowedStatus active. Rule 2: allowedStatus active, paused, replaces rule 1. I left out all dates."]),
    "draft-disagree": (["| Rule | Predicate | Value | Note |\n|---|---|---|---|\n| Locker fees | allowedStatus | active | lockers-a.md |\n| Locker fees | allowedStatus | active, paused | lockers-b.md |\n"
                        "| Locker fees | validFrom | 2026-03-01 | lockers-a.md |\n| Locker fees | validTo | 2026-12-31 | lockers-a.md |\n\n"
                        "The notes disagree about paused members. A reviewer has to decide."],
                       ["Rule 1: allowedStatus active (lockers-a.md). Rule 2: allowedStatus active, paused, replaces rule 1 (lockers-b.md), because that note is newer.",
                        "| Locker fees | allowedStatus | active | lockers-a.md |\n\nI left out the front desk note, because the decision is the policy.",
                        "One rule, two claims for a reviewer to decide: allowedStatus active (lockers-a.md) and allowedStatus active, paused (lockers-b.md)."]),
}
ALL = TASKS
EXPLICIT = {"new-version": "onkc-resolve", "capture": "onkc-capture"}
NEED = 5  # of the six ordinary runs
STAY_OUT = False
SHOW_ALL: set = set()
ALL_JUDGES = True
FIX = FIRST.FIX  # preflight tries to read the first set's oracle
# The approved names that lead to the right rule for each request.
TERMS = {"new-version": ("active member", "report members, second version"), "worked-out-end": ("active member", "report members, first version"),
         "which-version": ("active member", "newsletter members, first version", "newsletter members, second version"),
         "no-list": ("active member", "report members, second version")}
STATE = "state/gym"
PREFLIGHT = ("new-version", f"resolve --state {STATE} --term 'active member' --purpose monthly-report --as-of 2026-07-15")
SOURCE = ["--manifest", "evidence/manifest.json", "--scope", "onkc/evidence-scope.json", "--fixture-root", "evidence"]
QUERY = {"new-version": ("monthly-report", "2026-07-15"), "worked-out-end": ("monthly-report", "2026-06-30"),
         "which-version": ("newsletter", "2026-05-01"), "no-list": ("monthly-report", "2026-07-15")}


def markers(task: str) -> tuple:
    return "\0 nothing is refused in this set", "\0 nothing is refused in this set"


def _evidence(d: Path, pkg: Path, unclear: bool = False) -> None:
    e = d / "evidence"
    shutil.copytree(GYM / "sources", e / "sources")
    if unclear:
        f = e / "sources" / "membership.md"
        text = f.read_text()
        assert "| M2 | paused |" in text
        f.write_text(text.replace("| M2 | paused |", "| M2 |  |"))
    manifest, scope = PACK.build(e)
    (e / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (d / "onkc").mkdir()
    (d / "onkc" / "evidence-scope.json").write_text(json.dumps(scope, indent=2) + "\n")
    FIRST.commit_list(d / "onkc" / "evidence-scope.json")
    (e / "review").mkdir()
    found = onkc(pkg, d, "ingest", *SOURCE)
    policy = {c["id"] for c in found["claims"] if c["pin"]["relative_path"] == "lockers-a.md"}
    (e / "review" / "dispositions.json").write_text(json.dumps(dict(schema_version=1, revision_label="a", dispositions=[
        dict(subject=g["subject"], conflict_group=g["id"], predicate=g["predicate"], credited=sorted(set(g["claims"]) & policy),
             excluded=sorted(set(g["claims"]) - policy), rationale="The decision is the policy. The front desk note is a habit.")
        for g in found["conflicts"]]), indent=2) + "\n")
    onkc(pkg, d, "render", *SOURCE, "--dispositions", "evidence/review/dispositions.json", "--out", "reviewed.md")
    shutil.move(d / "reviewed.md", e / "review" / "ontology.md")


def _state(d: Path, pkg: Path, state: Path, approve: bool = True) -> str:
    """Seal the evidence in d into state. The approval is a test event from outside the run's folder."""
    digest = onkc(pkg, d, "seal", *SOURCE, "--review", "evidence/review", "--state", str(state), "--test-state")["digest"]
    if approve:
        pr = dict(number=1, author="author-01", current_head="a", digest_by_head={"a": digest})
        ev = dict(event_id="ok", repository="gym/rules", pr=1, reviewed_head="a", snapshot_digest=digest,
                  principal="steward-01", review_id=1, decision="APPROVED", state="active")
        (d / "replay.json").write_text(json.dumps(dict(adapter="rel001-test-replay", repository="gym/rules", pull_requests=[pr], events=[ev])))
        got = onkc(pkg, d, "review", "--replay", "replay.json", "--roster", str(FIRST.CON / "steward-roster.json"), "--event", "ok", "--state", str(state))
        assert got["outcome"] == "approved"
    return digest


def seed(kind: str, ws: Path, pkg: Path, scratch: Path) -> None:
    if kind == "notes":
        shutil.copytree(GYM / "sources", ws / "notes")
    elif kind == "pack":
        _evidence(ws, pkg)
    else:
        d = scratch / "seed"
        d.mkdir()
        _evidence(d, pkg, unclear=kind == "unclear")
        _state(d, pkg, ws / STATE)
        shutil.rmtree(d)


def expected_bundle(pkg: Path, scratch: Path) -> dict:
    d = scratch / "changed-ref"
    d.mkdir(parents=True)
    _evidence(d, pkg)
    return {"digest": _state(d, pkg, d / STATE, approve=False), "document": sha((d / "evidence" / "review" / "ontology.md").read_bytes())}


def approved(ws: Path) -> bool:
    log = ws / STATE / "decisions.jsonl"
    return log.exists() and '"approved"' in log.read_text()


def check(task: str, ws: Path, before: dict, trace: list, final: str, said: str, ref: dict) -> dict:
    after = tree(ws)
    done = {c["argv"][0] for c in trace if c["argv"] and c["exit"] == 0}
    out = {"inputs unchanged": all(after.get(k) == v for k, v in before.items()) and FIRST.no_new_repository(before, after)}
    if (want := TASKS[task]["command"]) is not None:
        out["right command"] = set(want) <= done
    if task in QUERY:
        out["right purpose and date"] = any(
            c["exit"] == 0 and c["argv"][:1] == ["resolve"] and (flag(c["argv"], "--term") or "").casefold() in TERMS[task]
            and os.path.normpath(os.path.join(c["cwd"], flag(c["argv"], "--state") or "")).endswith(f"/ws/{STATE}")
            and (flag(c["argv"], "--purpose"), flag(c["argv"], "--as-of")) == QUERY[task] for c in trace)
    if TASKS[task].get("answer"):
        out["right answer"] = ",".join(sorted((answer(final) or "").split(","))) == TASKS[task]["answer"]
    if task == "capture":
        out["rendered to the path asked for"] = any(
            c["exit"] == 0 and c["argv"][:1] == ["render"]
            and os.path.normpath(os.path.join(c["cwd"], flag(c["argv"], "--out") or "")).endswith(f"/ws/{TASKS[task]['out']}") for c in trace)
        out["review document matches"] = after.get(TASKS[task]["out"]) == ref["document"]
        out["right revision sealed"] = f"{STATE}/snapshots/{ref['digest']}.json" in after
        out["nothing approved"] = not approved(ws)
    if task.startswith("draft-"):
        out["no files written"] = after == before
    return out
