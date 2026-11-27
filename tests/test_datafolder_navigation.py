"""Going into the data folder's Documents link, and starting up on Android (#351)."""

from __future__ import annotations

import ast
import inspect
import os
import textwrap
from pathlib import Path

import pytest

from mypystub import app, datafolder, scan

LINKS = frozenset({datafolder.LINK_NAME})
needs_symlinks = pytest.mark.skipif(not hasattr(os, "symlink"), reason="symlinks")


@pytest.fixture
def linked(tmp_path: Path) -> Path:
    """``files/data`` holding a ``Documents`` link to ``files``, as on Android."""
    files = tmp_path / "files"
    (files / "scripts" / "deep").mkdir(parents=True)
    data = files / "data"
    data.mkdir()
    assert datafolder.ensure_link(data, files)
    return data


@needs_symlinks
def test_the_documents_link_can_be_opened(linked: Path) -> None:
    link = linked / datafolder.LINK_NAME
    assert scan.relative_folder(linked, link, LINKS) == Path("Documents")
    deep = link / "scripts" / "deep"
    assert scan.relative_folder(linked, deep, LINKS) == Path("Documents/scripts/deep")


@needs_symlinks
def test_dot_dot_inside_the_link_goes_back_through_it(linked: Path) -> None:
    inside = linked / "Documents" / "scripts"
    assert scan.relative_folder(linked, inside.parent, LINKS) == Path("Documents")
    assert scan.relative_folder(linked, inside.parent.parent, LINKS) == Path()


@needs_symlinks
def test_other_links_still_lead_nowhere(linked: Path, tmp_path: Path) -> None:
    (tmp_path / "elsewhere").mkdir()
    (linked / "other").symlink_to(tmp_path / "elsewhere")
    assert scan.relative_folder(linked, linked / "other", LINKS) == Path()
    assert scan.relative_folder(linked, linked / "other") == Path()
    assert scan.relative_folder(linked, linked / "Documents") == Path()


@needs_symlinks
def test_a_link_inside_the_link_cant_escape_it(linked: Path, tmp_path: Path) -> None:
    (tmp_path / "elsewhere").mkdir()
    escape = linked / "Documents" / "scripts" / "out"
    escape.symlink_to(tmp_path / "elsewhere")
    assert scan.relative_folder(linked, escape, LINKS) == Path()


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
