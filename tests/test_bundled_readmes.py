"""The READMEs the Info view shows must render as they are written (#108)."""

import re
from pathlib import Path

import pytest

import mypystub

BUNDLED = Path(mypystub.__file__).parent / "resources" / "examples"
READMES = sorted(BUNDLED.rglob("README.md"))


@pytest.mark.parametrize("path", READMES, ids=lambda p: str(p.relative_to(BUNDLED)))
def test_nested_lists_use_four_space_indents(path: Path) -> None:
    """Python-Markdown nests a list only when it is indented four spaces."""
    two_space = [
        number
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if re.match(r"^ {1,3}[-*+] ", line)
    ]
    assert not two_space, f"indent nested items by 4 spaces: lines {two_space}"


def test_each_top_level_folder_has_its_own_readme() -> None:
    """Each folder describes itself, shown pinned at its top, and Examples' own
    README names every folder."""
    top = (BUNDLED / "README.md").read_text(encoding="utf-8")
    folders = sorted(
        p.name for p in BUNDLED.iterdir() if p.is_dir() and p.name != "__pycache__"
    )
    assert folders
    for name in folders:
        assert (BUNDLED / name / "README.md").is_file(), f"{name}/ has no README.md"
        assert f"`{name}/`" in top, f"README.md doesn't name {name}/"


@pytest.mark.parametrize("path", READMES, ids=lambda p: str(p.relative_to(BUNDLED)))
def test_examples_readmes_are_written_for_users(path: Path) -> None:
    """Info shows these in the app, so they leave repository details out."""
    text = path.read_text(encoding="utf-8").lower()
    for developer_word in ("pytest", "symlink", "claude.md", "briefcase bundles"):
        assert developer_word not in text
