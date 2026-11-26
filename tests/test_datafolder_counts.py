"""A linked folder's counts skip what the List hides in it (#358)."""

import sys
from pathlib import Path

import pytest

from mypystub import datafolder, scan


@pytest.fixture
def linked(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Android's layout: the data folder links to files/, which holds the app's own."""
    files = tmp_path / "files"
    for name in ("chaquopy", "config", "data", "log"):
        (files / name).mkdir(parents=True)
    (files / "scripts").mkdir()
    (files / "scripts" / "a.py").write_text('"""A."""\n')
    data = files / "data"
    datafolder.ensure_link(data, files)
    monkeypatch.setattr(sys, "platform", "android")
    return data / datafolder.LINK_NAME


def test_the_counts_do_not_include_the_apps_own_folders(linked: Path) -> None:
    assert scan.folder_summary(linked) == "1 subfolder"


def test_an_ordinary_folder_is_counted_as_before(tmp_path: Path) -> None:
    (tmp_path / "chaquopy").mkdir()
    (tmp_path / "other").mkdir()
    assert scan.folder_summary(tmp_path) == "2 subfolders"


def test_the_hidden_names_are_those_of_the_platform(linked: Path, monkeypatch) -> None:
    assert datafolder.hidden_in_link("android", linked) == datafolder.ANDROID_INTERNAL
    assert datafolder.hidden_in_link("linux", linked) == frozenset()
