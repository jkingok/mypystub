"""The data folder's old ``Documents`` link is taken away at startup."""

from __future__ import annotations

import ast
import inspect
import os
import textwrap
from pathlib import Path

import pytest

from mypystub import app, datafolder

needs_symlinks = pytest.mark.skipif(not hasattr(os, "symlink"), reason="symlinks")


@pytest.fixture
def files(tmp_path: Path) -> Path:
    """Android's layout: ``files`` holding the data folder and older scripts."""
    files = tmp_path / "files"
    (files / "scripts").mkdir(parents=True)
    (files / "scripts" / "a.py").write_text('"""A."""\n')
    (files / "data").mkdir()
    return files


@needs_symlinks
def test_the_link_goes_and_what_it_pointed_to_stays(files: Path) -> None:
    link = files / "data" / datafolder.LINK_NAME
    link.symlink_to(files, target_is_directory=True)
    assert datafolder.remove_link(files / "data") is True
    assert not link.is_symlink() and not link.exists()
    assert (files / "scripts" / "a.py").read_text() == '"""A."""\n'
    assert (files / "data").is_dir()


def test_a_real_documents_folder_is_left_alone(files: Path) -> None:
    real = files / "data" / datafolder.LINK_NAME
    real.mkdir()
    (real / "mine.py").write_text("print(1)\n")
    assert datafolder.remove_link(files / "data") is False
    assert (real / "mine.py").exists()


def test_nothing_to_remove(files: Path) -> None:
    assert datafolder.remove_link(files / "data") is False
    assert datafolder.remove_link(files / "missing") is False


def test_startup_removes_the_link_and_makes_none() -> None:
    source = inspect.getsource(app.MyApp.prepare_folders)
    assert "datafolder.remove_link(data)" in source
    assert "symlink" not in source


def test_paths_are_not_read_before_startup() -> None:
    """On Android, Toga's paths need the Activity, which startup brings."""
    init = ast.parse(textwrap.dedent(inspect.getsource(app.MyApp.__init__)))
    assert "paths" not in {
        node.attr for node in ast.walk(init) if isinstance(node, ast.Attribute)
    }
    startup = textwrap.dedent(inspect.getsource(app.MyApp.finish_startup))
    assert startup.index("self.prepare_folders()") < startup.index(
        "MyApp.startup_into("
    )
