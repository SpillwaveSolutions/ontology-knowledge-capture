"""`./scripts/conformance core`: ticket B cases E01-E04, E05a and E06-E09 against A's lock.

The harness reads the oracle answers under fixtures/enrollment/v1/expected/. The
core under test never does: it receives only manifests, source bytes, the trusted
scope, the review replay and the roster.
"""
from __future__ import annotations

import json
import random
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from core.canon import digest  # noqa: E402
from core.ingest import ingest  # noqa: E402
from core.pipeline import load_json, seal_revision  # noqa: E402
from core.resolve import compare, resolve  # noqa: E402
from core.review import ReviewSource, decide  # noqa: E402
from core.snapshot import build_records, seal  # noqa: E402
from core.sources import EvidenceScope, SourceReader  # noqa: E402
from core.store import Store, StoreError  # noqa: E402

FIX = ROOT / "fixtures" / "enrollment" / "v1"
CON = ROOT / "contracts" / "rel-001" / "v1"
EXP = FIX / "expected"
REV = {
    "a": (FIX / "manifest.json", FIX / "review"),
    "b": (FIX / "revisions" / "b" / "manifest.json", FIX / "revisions" / "b" / "review"),
    "holdout": (FIX / "holdout" / "manifest.json", FIX / "holdout" / "review"),
}
MARKER = "DENIED-V1-7Q"


class Run:
    def __init__(self):
        self.results = []

    def check(self, case, ok, detail=""):
        self.results.append((case, bool(ok), detail))
        return ok


def scope():
    return EvidenceScope.from_json(load_json(CON / "evidence-scope.json"))


def e01(run):
    sc = scope()
    for label, (mp, _) in REV.items():
        m = load_json(mp)
        first = ingest(m, FIX, sc)
        rev = dict(m, entries=list(reversed(m["entries"])))
        second = ingest(rev, FIX, sc)
        exp = load_json(EXP / f"ingest-{label}.json")
        same = (first["claims"] == second["claims"] and first["conflicts"] == second["conflicts"]
                and first["pins"] == second["pins"])
        run.check(f"E01 repeat ingest is identical ({label})", same)
        run.check(f"E01 claims match oracle ({label})", first["claims"] == exp["claims"],
                  f"{len(first['claims'])} vs {len(exp['claims'])}")
        run.check(f"E01 conflicts and pins match oracle ({label})",
                  first["conflicts"] == exp["conflicts"] and first["pins"] == exp["pins"])
        ids = [c["id"] for c in first["claims"]]
        run.check(f"E01 zero duplicate claims ({label})", len(ids) == len(set(ids)))
        both = ingest(dict(m, entries=m["entries"] + m["entries"]), FIX, sc)
        run.check(f"E01 ingesting twice in one pass adds nothing ({label})", both["claims"] == first["claims"])
        run.check(f"E01 refusals match oracle ({label})",
                  [(r["entry_id"], r["reason"], r["ref"]) for r in first["refusals"]]
                  == [(r["entry_id"], r["reason"], r["ref"]) for r in exp["refusals"]])


def e02(run):
    sc_json = load_json(CON / "evidence-scope.json")
    m = load_json(REV["a"][0])
    with tempfile.TemporaryDirectory() as tmp:
        fx = Path(tmp) / "v1"
        shutil.copytree(FIX, fx)
        denied = next(e for e in m["entries"] if e.get("declared_permission"))
        denied_path = str((fx / denied["root"] / denied["relative_path"]).resolve())
        base_claims = None

        def run_case(name, mutate, expect_reason, grant_mutated=True):
            nonlocal base_claims
            mm = json.loads(json.dumps(m))
            target = mutate(mm)
            sj = json.loads(json.dumps(sc_json))
            if grant_mutated and target is not None:
                g = {k: target[k] for k in ("family", "source_id", "root", "relative_path", "revision", "anchor")}
                sj["grants"].append(g)
            reader = SourceReader()
            out = ingest(mm, fx, EvidenceScope.from_json(sj), reader)
            reasons = {r["entry_id"]: r["reason"] for r in out["refusals"]}
            tid = target["entry_id"] if target else denied["entry_id"]
            run.check(f"E02 {name} refused as {expect_reason}", reasons.get(tid) == expect_reason,
                      str(reasons))
            run.check(f"E02 {name}: denied source never opened", denied_path not in reader.opened)
            blob = json.dumps(out)
            run.check(f"E02 {name}: no denied marker downstream", MARKER not in blob)
            # independent valid inputs keep their pins
            valid = {e["entry_id"] for e in mm["entries"]} - set(reasons)
            kept = {c["pin"]["anchor"] for c in out["claims"]}
            run.check(f"E02 {name}: valid inputs keep their pins",
                      all(e["anchor"] in kept for e in mm["entries"] if e["entry_id"] in valid and e["assertions"]))
            return out

        def self_allow(mm):
            return None  # the denied entry already declares allow; no grant is added
        run_case("self-declared allow", self_allow, "not-granted", grant_mutated=False)

        def missing_anchor(mm):
            e = next(x for x in mm["entries"] if x["entry_id"] == "census-rule")
            e["anchor"] = "census-rule-v0"
            return e
        run_case("missing anchor", missing_anchor, "anchor-missing")

        def bad_pin(mm):
            e = next(x for x in mm["entries"] if x["entry_id"] == "outreach-rule")
            e["sha256"] = e["revision"] = "0" * 64
            return e
        run_case("bad byte pin", bad_pin, "sha256-mismatch")

        def escape(mm):
            e = next(x for x in mm["entries"] if x["entry_id"] == "roster-path")
            e["relative_path"] = "../../../contracts/rel-001/v1/evidence-scope.json"
            return e
        run_case("path outside root", escape, "path-escape")

        def denied_granted_in_manifest_only(mm):
            e = next(x for x in mm["entries"] if x["entry_id"] == denied["entry_id"])
            e["declared_permission"] = "allow"
            e["requested_scope"] = "everything"
            return None
        run_case("manifest widens its own scope", denied_granted_in_manifest_only, "not-granted",
                 grant_mutated=False)

        # symlink escape: a granted path that is a symlink to the denied record
        link = fx / "sources" / "dekc" / "lineage" / "roster.md"
        link.unlink()
        link.symlink_to(fx / denied["root"] / denied["relative_path"])
        reader = SourceReader()
        out = ingest(m, fx, EvidenceScope.from_json(sc_json), reader)
        reasons = {r["entry_id"]: r["reason"] for r in out["refusals"]}
        run.check("E02 symlink to a denied record is refused", reasons.get("roster-path") == "symlink", str(reasons))
        run.check("E02 symlink: denied bytes never read", denied_path not in reader.opened)


def sealed(label, reader=None):
    mp, rd = REV[label]
    return seal_revision(mp, rd, FIX, scope(), reader)


def e03(run):
    snap = sealed("a")
    recs = {r["id"]: r for r in snap["manifest"]["records"]}
    lock = load_json(CON / "lock.json")
    adv = recs[lock["symbols"]["ADVISING"]]
    status_claims = [c for c in adv["claims"] if c["predicate"] == "allowedStatus"]
    run.check("E03 both advising status observations stay visible with their pins",
              len(status_claims) == 2 and len({c["pin"]["family"] for c in status_claims}) == 2)
    run.check("E03 the two claims share one conflict group",
              len({c["conflict_group"] for c in status_claims}) == 1 and status_claims[0]["conflict_group"])
    census = recs[lock["symbols"]["CENSUS"]]
    run.check("E03 'enrolled' stays on two distinct rules (no identity merge)",
              {"enrolled"} <= {c["object"]["value"] for c in census["claims"] if c["predicate"] == "alias"}
              and adv["id"] != census["id"])
    # unreviewed: candidate snapshot resolves nothing
    r = resolve(snap, "enrolled", "advising-outreach", "2026-10-01", approved=False)
    exp = next(c for c in load_json(EXP / "resolve.json")["cases"] if c["case"] == "E03-unreviewed")
    run.check("E03 unreviewed rule is excluded", (r["result"], r.get("reason")) == (exp["result"], exp["reason"]))
    # without a disposition the advising rule is blocked from use even in a sealed snapshot
    cand = ingest(load_json(REV["a"][0]), FIX, scope())
    blocked = seal(cand, build_records(cand, []), scope(), {"review/ontology.md": b""})
    run.check("E03 a rule with an undisposed conflict is blocked", adv["id"] in blocked["blocked"])


def review_all(store, snaps):
    replay = load_json(CON / "review-replay.json")
    roster = load_json(CON / "steward-roster.json")
    src = ReviewSource(replay)
    by_digest = {s["digest"]: s for s in snaps.values()}
    receipts = {}
    for ev in replay["events"]:
        pr = src.prs[ev["pr"]]
        local = by_digest.get(pr["digest_by_head"].get(ev["reviewed_head"]))
        rec = decide(ev, src, roster, local["digest"] if local else None)
        if rec["outcome"] == "approved":
            store.put(local)
        store.record(rec)
        receipts[ev["event_id"]] = rec
    return receipts


def e04_e05a_e06_e09(run):
    snaps = {k: sealed(k) for k in REV}
    lock = load_json(CON / "lock.json")
    for k, s in snaps.items():
        run.check(f"snapshot digest matches oracle ({k})", s["digest"] == lock["digests"][k],
                  f"{s['digest'][:12]} vs {lock['digests'][k][:12]}")
    with tempfile.TemporaryDirectory() as tmp:
        store = Store(Path(tmp) / "state", test=True)
        # caller cannot approve: no event, no approval
        run.check("E04 a sealed snapshot is not approved by being stored", not store.is_approved(snaps["a"]["digest"]))
        receipts = review_all(store, snaps)
        for e in load_json(EXP / "review.json")["events"]:
            got = receipts[e["event_id"]]["outcome"]
            run.check(f"E04 {e['event_id']} -> {e['outcome']}", got == e["outcome"], got)
        run.check("E04 A remains readable after B is returned and rejected",
                  store.read_approved()["digest"] in (snaps["a"]["digest"], snaps["holdout"]["digest"])
                  and store.is_approved(snaps["a"]["digest"]))
        run.check("E04 receipts carry no source text", MARKER not in store.log.read_text()
                  and "registration" not in store.log.read_text())
        # E05a: B carries no approval and an explicit request for B fails closed
        run.check("E05a revision B is not approved", not store.is_approved(snaps["b"]["digest"]))
        try:
            store.read_approved(snaps["b"]["digest"])
            run.check("E05a approved read of B refused", False)
        except StoreError as err:
            run.check("E05a approved read of B refused", str(err) == "snapshot-not-approved")
        cases = {c["case"]: c for c in load_json(EXP / "resolve.json")["cases"]}
        r = resolve(snaps["b"], "enrolled", "annual-census", "2026-10-01", approved=store.is_approved(snaps["b"]["digest"]))
        run.check("E05a resolve against B fails closed", r["result"] == cases["E05a-b-requested"]["result"]
                  and r.get("reason") == cases["E05a-b-requested"]["reason"])
        # every edit kind changes the digest
        base = snaps["a"]
        cand = ingest(load_json(REV["a"][0]), FIX, scope())
        disp = load_json(REV["a"][1] / "dispositions.json")["dispositions"]
        docs = {"review/ontology.md": (REV["a"][1] / "ontology.md").read_bytes()}
        edits = {}
        rec = build_records(cand, disp)
        r1 = json.loads(json.dumps(rec))
        next(c for x in r1 for c in x["claims"] if c["predicate"] == "definition")["object"]["value"] += " Edited."
        edits["rule or claim text"] = seal(cand, r1, scope(), docs)["digest"]
        r2 = json.loads(json.dumps(rec))
        r2[0]["dispositions"] = r2[0]["dispositions"]
        c2 = json.loads(json.dumps(cand))
        c2["pins"][0]["anchor"] += "-x"
        edits["evidence pin"] = seal(c2, rec, scope(), docs)["digest"]
        c3 = json.loads(json.dumps(cand))
        c3["requested_scope"] = "other-scope"
        edits["scope"] = seal(c3, rec, scope(), docs)["digest"]
        edits["review document"] = seal(cand, rec, scope(), {"review/ontology.md": docs["review/ontology.md"] + b"\n"})["digest"]
        edits["evidence bytes (revision B)"] = snaps["b"]["digest"]
        for what, d in edits.items():
            run.check(f"E05a editing the {what} drops approval", d != base["digest"] and not store.is_approved(d))
        # restart: a fresh Store over the same directory reproduces A
        store2 = Store(Path(tmp) / "state")
        a2 = store2.read_approved(snaps["a"]["digest"])
        ra = resolve(a2, "enrolled", "annual-census", "2026-10-01", approved=True,
                     rows=a2["rows"]["registration-rows"]["rows"])
        rb = resolve(base, "enrolled", "annual-census", "2026-10-01", approved=True,
                     rows=base["rows"]["registration-rows"]["rows"])
        run.check("E05a A is reproducible after restart (digest and citations)",
                  a2["digest"] == base["digest"] and ra == rb)

        # E06, E07, E09
        approved = {k: store2.is_approved(s["digest"]) for k, s in snaps.items()}
        lock_ids = lock["symbols"]
        for c in cases.values():
            if not c["case"].startswith(("E06", "E07", "E09")):
                continue
            snap = snaps[c["revision"]]
            q = c["query"]
            rows = snap["rows"]["registration-rows"]["rows"] if "members" in c else None
            got = resolve(snap, q["term"], q["purpose"], q["as_of"], approved=approved[c["revision"]], rows=rows)
            ok = got["result"] == c["result"] and got.get("reason") == c.get("reason")
            if "rule" in c:
                ok = ok and got.get("rule") == c["rule"]
                ok = ok and got.get("approved_digest") == snap["digest"] and got.get("citations")
            if "members" in c:
                ok = ok and got.get("members") == c["members"]
            if "options" in c:
                ok = ok and got.get("options") == c["options"]
            run.check(f"{c['case']} -> {c['result']}", ok, json.dumps({k: got.get(k) for k in
                                                                         ("result", "reason", "rule", "members")}))
        run.check("E06 rule IDs are the locked ULIDs",
                  {lock_ids["CENSUS"], lock_ids["ADVISING"]} <= {r["id"] for r in snaps["a"]["manifest"]["records"]})


def e08(run):
    exp = load_json(EXP / "roster.json")
    sets = {"expected": [f"S{n:05d}" for n in range(1, 32001)],
            "observed": [f"S{n:05d}" for n in range(1, 32000)] + ["S32001"]}
    sets["control"] = list(reversed(sets["expected"]))
    for c in exp["cases"]:
        r = compare(sets[c["left"]], sets[c["right"]])
        ok = (r["expected_unique"], r["observed_unique"], r["equal"], r["missing"], r["unexpected"]) == \
             (c["left_count"], c["right_count"], c["equal"], c["missing"], c["unexpected"])
        run.check(f"{c['case']}: equal={c['equal']} missing={c['missing']} unexpected={c['unexpected']}", ok)
    shuffled = list(sets["expected"])
    random.Random(7).shuffle(shuffled)
    run.check("E08 shuffled identical roster matches", compare(sets["expected"], shuffled)["equal"])


def main(argv=None) -> int:
    run = Run()
    for step in (e01, e02, e03, e04_e05a_e06_e09, e08):
        try:
            step(run)
        except Exception as exc:  # report, do not hide
            run.check(f"{step.__name__} raised", False, repr(exc))
    failed = [r for r in run.results if not r[1]]
    for case, ok, detail in run.results:
        print(f"{'pass' if ok else 'FAIL'}  {case}" + (f"  [{detail}]" if not ok and detail else ""))
    print(f"core: {'FAIL' if failed else 'ok'} ({len(run.results) - len(failed)}/{len(run.results)} checks)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
