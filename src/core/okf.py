"""Write and read ONKC records as OKF Markdown (front matter keys under x-onkc-)."""
from __future__ import annotations

from pathlib import Path

import yaml

from .snapshot import values

class _NoAliasDumper(yaml.SafeDumper):
    def ignore_aliases(self, data):
        return True


TYPE_DIRS = {"OntologyConcept": "concepts", "Property": "properties", "BusinessRule": "rules"}


def record_to_markdown(rec: dict) -> str:
    title = " vs ".join(str(v["value"]) for v in values(rec, "label")) or rec["id"]
    meta = {"type": rec["type"], "title": title, "status": "draft", "x-onkc-id": rec["id"],
            "x-onkc-kind": rec["kind"], "x-onkc-claims": rec["claims"], "x-onkc-dispositions": rec["dispositions"]}
    lines = [f"# {title}", "", "| Claim | Predicate | Value | Basis | Status | Source | Anchor | Conflict |",
             "|---|---|---|---|---|---|---|---|"]
    for c in rec["claims"]:
        obj = c["object"].get("value", c["object"].get("id"))
        lines.append(f"| `{c['id']}` | {c['predicate']} | {str(obj).replace('|', '/')} | {c['basis']} | "
                     f"{c['status']} | {c['pin']['family']}:{c['pin']['source_id']} | {c['pin']['anchor']} | "
                     f"{c['conflict_group'] or ''} |")
    head = yaml.dump(meta, Dumper=_NoAliasDumper, sort_keys=False, allow_unicode=True, width=1000)
    return f"---\n{head}---\n\n" + "\n".join(lines) + "\n"


def write_records(records: list[dict], out: Path) -> list[Path]:
    paths = []
    for r in records:
        p = Path(out) / TYPE_DIRS[r["type"]] / f"{r['id']}.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(record_to_markdown(r), encoding="utf-8")
        paths.append(p)
    return paths


def read_records(root: Path) -> list[dict]:
    recs = []
    for d in TYPE_DIRS.values():
        for p in sorted((Path(root) / d).glob("*.md")):
            text = p.read_text(encoding="utf-8")
            _, head, _ = text.split("---\n", 2)
            m = yaml.safe_load(head)
            recs.append({"id": m["x-onkc-id"], "type": m["type"], "kind": m["x-onkc-kind"],
                         "claims": m["x-onkc-claims"], "dispositions": m["x-onkc-dispositions"]})
    return sorted(recs, key=lambda r: r["id"])
