"""The imports match docs/code-map.md (F-015, ticket 33)."""
import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2] / "src"
VIEWS_MAY_USE = {"canon", "ingest", "period", "snapshot"}


def imported(f):
    """Each module of this plugin that the file imports, anywhere in it, as package.module."""
    out = set()
    for n in ast.walk(ast.parse(f.read_text())):
        if isinstance(n, ast.Import):
            out |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            base = ".".join(x for x in ((f.parent.name if n.level else ""), n.module or "") if x)
            out |= {base} if "." in base else {f"{base}.{a.name}" for a in n.names}
    return {m for m in out if m.split(".")[0] in ("core", "views", "exports", "approval", "onkc")}


def modules(package):
    return sorted((SRC / package).glob("*.py"))


@pytest.mark.parametrize("package,allowed", [("core", {"core"}), ("views", {"views", "core"}), ("exports", {"exports", "views", "core"}), ("approval", {"approval", "core"})])
def test_each_folder_imports_only_what_the_map_allows(package, allowed):
    for f in modules(package):
        extra = {m for m in imported(f) if m.split(".")[0] not in allowed}
        assert extra == ({"views.render"} if f.name == "store.py" else set()), f


def test_the_renderer_uses_only_the_parts_that_never_reach_the_store():
    used = {m.split(".")[1] for f in modules("views") for m in imported(f) if m.startswith("core.")}
    assert used <= VIEWS_MAY_USE
    todo, seen = set(used), set()
    while todo:
        name = todo.pop()
        seen.add(name)
        todo |= {m.split(".")[1] for m in imported(SRC / "core" / f"{name}.py")} - seen
    assert "store" not in seen
