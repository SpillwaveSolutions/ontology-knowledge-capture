"""A throwaway Git project for tests. ONKC reads the source list from its current commit."""
import json
import os
import subprocess
from pathlib import Path

LIST = Path("onkc/evidence-scope.json")


def git(repo, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    who = ["-c", "user.name=Dana Example", "-c", "user.email=dana@example.com", "-c", "commit.gpgsign=false"]
    return subprocess.run(["git", "-C", str(repo), *who, *args], check=True, capture_output=True, text=True, env=env).stdout.strip()


def commit_list(repo, scope=None):
    """Commit the source list of a project. Make the repository first if there is none."""
    repo = Path(repo)
    if not (repo / ".git").exists():
        git(repo, "init", "-q")
    if scope is not None:
        (repo / LIST).parent.mkdir(exist_ok=True)
        (repo / LIST).write_text(json.dumps(scope))
    git(repo, "add", "-f", str(LIST))
    git(repo, "commit", "-q", "--allow-empty", "-m", "change the list")
