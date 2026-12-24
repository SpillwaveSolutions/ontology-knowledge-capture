"""Builds the manifest and scope for the invented gym. The IDs are fixed, so the output is always the same."""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = ("ONTOLOGY MEMBERSHIP MEMBERSHIP_CONCEPT MEMBER_ID STATUS EFFECTIVE REPORT_OLD REPORT_NEW NEWS_OLD NEWS_NEW LOCKER").split()
ID = {n: f"01MCCCCCCC{i:016d}" for i, n in enumerate(NAMES, 1)}
KIND = {"MEMBERSHIP": ("OntologyConcept", "class"), "MEMBERSHIP_CONCEPT": ("OntologyConcept", "concept"),
        **{n: ("Property", "datatype") for n in ("MEMBER_ID", "STATUS", "EFFECTIVE")},
        **{n: ("BusinessRule", "rule") for n in ("REPORT_OLD", "REPORT_NEW", "NEWS_OLD", "NEWS_NEW", "LOCKER")}}


def column(name, label, field, datatype):
    return [(name, "label", label), (name, "domain", "@MEMBERSHIP"), (name, "field", field), (name, "datatype", datatype),
            (name, "minCount", 1), (name, "maxCount", 1)]


def rule(name, label, definition, purpose, statuses, start=None, end=None):
    out = [(name, "label", label), (name, "alias", "active member"), (name, "definition", definition), (name, "purpose", purpose),
           (name, "allowedStatus", statuses), (name, "appliesTo", "@MEMBERSHIP"), (name, "statusBy", "@STATUS"),
           (name, "distinctBy", "@MEMBER_ID")]
    return out + [(name, p, v) for p, v in (("validFrom", start), ("validTo", end)) if v]


GRAIN = "One row per membership, with its status and the day that status takes effect."
CLAIMS = {
    ("dekc", "membership.md", "membership-grain"): [
        ("MEMBERSHIP", "label", "Membership"), ("MEMBERSHIP", "definition", GRAIN),
        ("MEMBERSHIP_CONCEPT", "label", "Membership"), ("MEMBERSHIP_CONCEPT", "definition", GRAIN),
        ("MEMBERSHIP_CONCEPT", "conceptOf", "@MEMBERSHIP"),
        *column("MEMBER_ID", "member id", "membership.member_id", "xsd:string"),
        *column("STATUS", "status", "membership.status", "xsd:string"),
        *column("EFFECTIVE", "effective date", "membership.effective_date", "xsd:date")],
    ("dekc", "membership.md", "membership-rows"): [],
    ("pkc", "report.md", "report-rule"): rule(
        "REPORT_OLD", "Report members, first version", "The report counts a member whose status is active or paused.",
        "monthly-report", ["active", "paused"], "2026-01-01"),
    ("pkc", "report-change.md", "report-change"): rule(
        "REPORT_NEW", "Report members, second version", "The report counts a member only when their status is active.",
        "monthly-report", ["active"], "2026-07-01") + [("REPORT_NEW", "replaces", "@REPORT_OLD")],
    ("pkc", "newsletter.md", "newsletter-rule"): rule(
        "NEWS_OLD", "Newsletter members, first version", "The newsletter goes to members whose status is active.",
        "newsletter", ["active"], "2026-02-01"),
    ("pkc", "newsletter-change.md", "newsletter-change"): rule(
        "NEWS_NEW", "Newsletter members, second version", "The newsletter goes to members whose status is active or paused.",
        "newsletter", ["active", "paused"]) + [("NEWS_NEW", "replaces", "@NEWS_OLD")],
    ("pkc", "lockers-a.md", "locker-rule"): rule(
        "LOCKER", "Locker fees", "Locker fees apply to a member whose status is active.", "locker-fees", ["active"],
        "2026-03-01", "2026-12-31"),
    ("pkc", "lockers-b.md", "locker-desk"): [("LOCKER", "allowedStatus", ["active", "paused"])],
}


def build(root: Path = HERE) -> tuple[dict, dict]:
    entries = []
    for (family, name, anchor), claims in CLAIMS.items():
        sha = hashlib.sha256((root / "sources" / name).read_bytes()).hexdigest()
        entries.append({
            "entry_id": anchor, "family": family, "source_id": f"{family}:{name.removesuffix('.md')}", "root": "sources",
            "relative_path": name, "revision": sha, "sha256": sha, "anchor": anchor,
            "kind": "rows" if anchor.endswith("-rows") else "assertions", "requested_scope": "gym",
            "assertions": [{"subject": ID[s], "predicate": p, "basis": "observed",
                            "object": {"id": ID[v[1:]]} if str(v).startswith("@") else {"value": v}} for s, p, v in claims]})
    manifest = {"schema_version": 1, "fixture_id": "changed-rules-v1", "revision_label": "a", "ontology_id": ID["ONTOLOGY"],
                "subjects": [{"id": ID[n], "type": t, "kind": k} for n, (t, k) in KIND.items()], "entries": entries}
    keys = ("family", "source_id", "root", "relative_path", "revision", "anchor")
    scope = {"schema_version": 1, "scope_id": "gym-v1", "actor": "tester", "grants": [{k: e[k] for k in keys} for e in entries]}
    return manifest, scope


if __name__ == "__main__":
    out = Path(sys.argv[1])
    for name, data in zip(("manifest.json", "scope.json"), build()):
        (out / name).write_text(json.dumps(data, indent=2) + "\n")
