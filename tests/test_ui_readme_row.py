"""A folder's README, pinned as a row just below ".." (#399).

Skipped where toga_dummy isn't installed, such as on device.
"""

import os
from pathlib import Path

import pytest

pytest.importorskip("toga_dummy")
os.environ["TOGA_BACKEND"] = "toga_dummy"

import toga

from mypystub import row_info, ui
from tests.support_ui import row, run, tap, titles


@pytest.fixture
def pages(proto: ui.Prototype, monkeypatch: pytest.MonkeyPatch) -> list[tuple]:
    """README pages shown, as (title, file), instead of opening a screen."""
    shown: list[tuple] = []
    monkeypatch.setattr(
        proto, "show_readme", lambda title, path: shown.append((title, path))
    )
    return shown


def test_the_readme_sits_below_up(
    proto: ui.Prototype, app: toga.App, docs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (docs / "a" / "README.md").write_text("# About a\n")
    tap(proto, "a", monkeypatch, app)
    assert titles(proto)[:2] == ["..", "README.md"]
    pinned = row(proto, "README.md")
    assert pinned.subtitle == "About this folder"
    assert row_info.row_type(pinned) == "readme"


def test_no_row_without_a_readme(
    proto: ui.Prototype, app: toga.App, monkeypatch: pytest.MonkeyPatch
) -> None:
    tap(proto, "a", monkeypatch, app)
    assert not any(row_info.row_type(r) == "readme" for r in proto.script_list.data)


def test_documents_own_readme_shows_at_its_top(proto: ui.Prototype, docs: Path) -> None:
    """At a category's top, below "Back to categories", any letter case."""
    (docs / "readme.txt").write_text("Mine\n")
    proto.reload_menu(proto.script_list)
    assert titles(proto)[:2] == ["..", "readme.txt"]


def test_not_on_the_category_list(
    proto: ui.Prototype, app: toga.App, docs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (docs / "README.md").write_text("# Docs\n")
    tap(proto, "..", monkeypatch, app)
    assert titles(proto) == ["Examples", "Documents"]


def test_tap_and_info_open_it(
    proto: ui.Prototype,
    app: toga.App,
    docs: Path,
    pages: list[tuple],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    readme = docs / "a" / "README.md"
    readme.write_text("# About a\n")
    tap(proto, "a", monkeypatch, app)
    tap(proto, "README.md", monkeypatch, app)
    run(app, proto.show_info(row(proto, "README.md")))
    assert pages == [("README.md", readme), ("README.md", readme)]
    assert proto.subfolder == Path("a")  # still in the folder, nothing ran


def test_setup_says_theres_nothing_to_run(
    proto: ui.Prototype,
    app: toga.App,
    docs: Path,
    messages: list[tuple],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (docs / "a" / "README.md").write_text("# About a\n")
    tap(proto, "a", monkeypatch, app)
    run(app, proto.run_with(row(proto, "README.md")))
    said = "README.md describes this folder, so there's nothing to run. Tap it"
    assert messages == [("README.md", f"{said} to read it.")]


def test_the_folder_row_still_peeks_at_it(
    proto: ui.Prototype, docs: Path, pages: list[tuple], app: toga.App
) -> None:
    """Info on the folder, from its parent, shows the README as before."""
    readme = docs / "a" / "README.md"
    readme.write_text("# About a\n")
    proto.reload_menu(proto.script_list)
    run(app, proto.show_info(row(proto, "a")))
    assert pages == [("a", readme)]
