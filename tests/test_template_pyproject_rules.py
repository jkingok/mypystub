"""What the app skill says about pyproject.toml and Briefcase is true.

An agent that follows the skill runs its commands and edits what it's told to,
so a command that fails in a new project, or a rule that contradicts the file,
sends it off to "fix" settings that were right.
"""

import re
import tomllib
from pathlib import Path
from typing import Any

import pytest

from mypystub import new_items, scan, skills_folder

ROOT = Path(__file__).parent.parent
SKILL = (ROOT / "skills/mypystub-app/SKILL.md").read_text(encoding="utf-8")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A new project, as New makes it."""
    return new_items.create_project(tmp_path, "Weather Now")


def config_of(folder: Path) -> dict[str, Any]:
    """A folder's parsed ``pyproject.toml``."""
    return tomllib.loads((folder / "pyproject.toml").read_text(encoding="utf-8"))


def test_briefcase_finds_the_tests(project: Path) -> None:
    """``briefcase dev --test`` runs ``tests.<module>`` and reads its EXIT line."""
    runner = project / "tests/weather_now.py"
    assert ">>>>>>>>>> EXIT " in runner.read_text(encoding="utf-8")
    # Without it, pytest imports the runner as the app's package: same name
    assert (project / "tests/__init__.py").is_file()


def test_uv_run_pytest_has_what_it_needs(project: Path) -> None:
    """The package is importable, and pytest, ruff and Toga are installed."""
    config = config_of(project)
    assert config["tool"]["pytest"]["ini_options"]["pythonpath"] == ["src"]
    names = {
        re.split(r"[ @<>=~]", requirement)[0]
        for requirement in config["dependency-groups"]["dev"]
    }
    assert {"pytest", "ruff", "toga-core", "travertino"} <= names


def test_the_dev_group_uses_the_apps_toga(project: Path) -> None:
    config = config_of(project)
    app = config["tool"]["briefcase"]["app"]["weather_now"]
    toga = [r for r in config["dependency-groups"]["dev"] if "git+" in r]
    assert toga and set(toga) <= set(app["requires"])


def test_toga_console_is_the_launchers(project: Path) -> None:
    """Upstream's caps toga-core below 0.6, so pip can't install it with ours."""

    def console(config: dict[str, Any], name: str) -> list[str]:
        requires = config["tool"]["briefcase"]["app"][name]["requires"]
        return [r for r in requires if r.startswith("toga-console")]

    ours = console(config_of(ROOT), "mypystub")
    assert ours and console(config_of(project), "weather_now") == ours


def test_mypystub_reads_dependencies_only_from_project(project: Path) -> None:
    path = project / "pyproject.toml"
    text = path.read_text(encoding="utf-8")
    text = text.replace("dependencies = []", 'dependencies = ["humanize"]')
    path.write_text(text, encoding="utf-8")
    assert scan.scan_project(project)["dependencies"] == ["humanize"]


def test_the_skill_names_the_keys_that_are_repeated(project: Path) -> None:
    """Renaming in pyproject.toml alone would leave these behind."""
    bootstrap = (project / "src/weather_now/bootstrap.py").read_text(encoding="utf-8")
    assert "FORMAL_NAME" in bootstrap and "APP_ID" in bootstrap
    rename = next(row for row in SKILL.splitlines() if row.startswith("| Rename"))
    for key in ("name", "bundle", "formal_name", "display_name", "entry_point"):
        assert f"`{key}`" in rename


def test_the_prompt_asks_for_changes_to_a_new_project() -> None:
    """A chat can't see the template, so it mustn't write one from memory."""
    assert "never a whole pyproject.toml" in skills_folder.APP.instructions
    assert "Never write a project from nothing" in SKILL
