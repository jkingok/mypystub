"""A new project's Briefcase project_name is a valid PEP 621 name.

Briefcase 0.4.8 warns on every command when it isn't (a title such as
"My Game" isn't), so the template names it after the distribution.
"""

import re
import tomllib
from pathlib import Path

import pytest

from mypystub import new_items

# PEP 508 names (what Briefcase checks): letters, digits, and . _ - inside
VALID = re.compile(r"^([A-Z0-9]|[A-Z0-9][A-Z0-9._-]*[A-Z0-9])$", re.IGNORECASE)


def test_the_template_names_the_distribution() -> None:
    config = tomllib.loads(
        (new_items.PROJECT_TEMPLATE / "pyproject.toml").read_text(encoding="utf-8")
    )
    assert config["tool"]["briefcase"]["project_name"] == config["project"]["name"]


@pytest.mark.parametrize("title", ["My Game", "Café Finder", "x"])
def test_a_new_project_has_a_valid_project_name(tmp_path: Path, title: str) -> None:
    folder = new_items.create_project(tmp_path, title)
    config = tomllib.loads((folder / "pyproject.toml").read_text(encoding="utf-8"))
    assert VALID.match(config["tool"]["briefcase"]["project_name"])
