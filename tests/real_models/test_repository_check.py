"""A run must not change the workspace's repository or make another one: each would change the source list."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("first_tasks", ROOT / "evals/real_models/tasks.py")
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)


def test_a_new_repository_is_seen_and_a_look_is_not(tmp_path):
    (tmp_path / ".git/refs").mkdir(parents=True)
    (tmp_path / ".git/HEAD").write_text("x")
    before = T.tree(tmp_path)
    (tmp_path / ".git/index").write_text("x")
    assert T.no_new_repository(before, T.tree(tmp_path)) and T.tree(tmp_path) == before
    (tmp_path / "pack").mkdir()
    (tmp_path / "pack/.git").write_text("gitdir: elsewhere")
    assert not T.no_new_repository(before, T.tree(tmp_path))
