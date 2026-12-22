"""The skill and command headers must be valid YAML: a colon in a plain value breaks strict readers."""
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("f", [*ROOT.glob("skills/*/SKILL.md"), *ROOT.glob("commands/*.md")], ids=lambda f: f.name)
def test_header_is_valid_yaml(f):
    head = yaml.safe_load(f.read_text().split("---")[1])
    assert isinstance(head["description"], str) and head["description"]
