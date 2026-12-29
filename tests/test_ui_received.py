"""Share to MyPyStub: what other apps send is pasted into Documents' top.

Skipped where toga_dummy isn't installed, such as on device.
"""

import asyncio
import os
from collections.abc import Iterator
from pathlib import Path

import pytest

pytest.importorskip("toga_dummy")
os.environ["TOGA_BACKEND"] = "toga_dummy"

import toga
from togax_jkingok import clipboard, incoming

from mypystub import ui, ui_paste
from tests.support_ui import run, tap, titles


@pytest.fixture
def answers(proto: ui.Prototype, monkeypatch: pytest.MonkeyPatch) -> dict:
    """The messages shown."""
    state: dict = {"info": []}

    async def info(text: str, title: str | None = None) -> None:
        state["info"].append((title, text))

    monkeypatch.setattr(proto, "info", info)
    return state


@pytest.fixture(autouse=True)
def no_handler() -> Iterator[None]:
    incoming._pending.clear()
    yield
    incoming.on_receive(None)
    incoming._pending.clear()


def share(proto: ui.Prototype, app: toga.App, item: incoming.Received) -> None:
    """Share `item` to the app, then press Import on its preview."""
    run(app, proto.receive_shared(item))
    if proto._pending_import is not None:
        run(app, proto._do_import())


def test_a_shared_file_lands_in_the_documents_folder_open(
    proto: ui.Prototype,
    app: toga.App,
    docs: Path,
    tmp_path_factory: pytest.TempPathFactory,
    answers: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tap(proto, "a", monkeypatch, app)
    source = tmp_path_factory.mktemp("shared") / "tool.py"
    source.write_text("print('shared')\n")
    run(app, proto.receive_shared(clipboard.File(source)))
    assert proto.category == "Documents" and proto.subfolder == Path("a")
    assert proto._pending_import == ("file", str(source), docs / "a")
    run(app, proto._do_import())
    assert (docs / "a" / "tool.py").read_text() == "print('shared')\n"
    assert answers["info"][-1] == ("Shared", "Added tool.py.")
    assert "tool" in titles(proto)


@pytest.mark.parametrize("place", ["top", "Examples"])
def test_with_nothing_writable_open_it_lands_at_the_top_of_documents(
    proto: ui.Prototype,
    app: toga.App,
    docs: Path,
    tmp_path_factory: pytest.TempPathFactory,
    answers: dict,
    place: str,
) -> None:
    """The categories and the bundled examples are read-only."""
    proto.show_category(None if place == "top" else "Examples")
    proto.reload_menu(proto.script_list)
    source = tmp_path_factory.mktemp("shared") / "tool.py"
    source.write_text("1")
    run(app, proto.receive_shared(clipboard.File(source)))
    assert proto.category == "Documents" and proto.subfolder == Path()
    assert proto._pending_import == ("file", str(source), docs)


def test_an_open_project_is_closed_back_to_its_folder(
    proto: ui.Prototype,
    app: toga.App,
    docs: Path,
    tmp_path_factory: pytest.TempPathFactory,
    answers: dict,
) -> None:
    """A shared item goes beside the project, not into its entry points."""
    proto.subfolder = Path("a")
    proto.package_dir = docs / "a" / "b"
    source = tmp_path_factory.mktemp("shared") / "tool.py"
    source.write_text("1")
    run(app, proto.receive_shared(clipboard.File(source)))
    assert proto.package_dir is None
    assert proto._pending_import == ("file", str(source), docs / "a")


def test_a_shared_folder_is_placed_whole(
    proto: ui.Prototype,
    app: toga.App,
    docs: Path,
    tmp_path_factory: pytest.TempPathFactory,
    answers: dict,
) -> None:
    folder = tmp_path_factory.mktemp("shared") / "project"
    folder.mkdir()
    (folder / "main.py").write_text("x = 1\n")
    share(proto, app, incoming.Folder(folder))
    assert (docs / "project" / "main.py").read_text() == "x = 1\n"
    assert answers["info"][-1] == ("Shared", "Added project.")


def test_sharing_while_a_screen_is_open_says_to_finish_it(
    proto: ui.Prototype,
    app: toga.App,
    docs: Path,
    tmp_path_factory: pytest.TempPathFactory,
    answers: dict,
) -> None:
    source = tmp_path_factory.mktemp("shared") / "two.py"
    source.write_text("2")
    proto.preview_item(clipboard.File(source))  # a paste's preview
    run(app, proto.receive_shared(clipboard.File(source)))
    assert answers["info"] == [
        ("Shared to MyPyStub", ui_paste.BUSY_MESSAGE.format(name="two.py")),
    ]
    proto.cancel_import()
    assert proto.screen_bases == []


def test_items_waiting_from_launch_are_previewed_once_listened_for(
    proto: ui.Prototype,
    app: toga.App,
    docs: Path,
    tmp_path_factory: pytest.TempPathFactory,
    answers: dict,
) -> None:
    source = tmp_path_factory.mktemp("shared") / "waiting.py"
    source.write_text("1")
    incoming.receive(clipboard.File(source))
    proto.listen_for_shared()
    run(app, asyncio.sleep(0))
    assert proto._pending_import == ("file", str(source), docs)


def test_shared_text_is_previewed_like_pasted_text(
    proto: ui.Prototype, app: toga.App, docs: Path, answers: dict
) -> None:
    """Paste and sharing share one preview: text keeps its suggested name."""
    run(app, proto.receive_shared(clipboard.Text("print(1)\n", "tool.py")))
    assert proto._pending_import == ("text", "print(1)\n", docs)
    assert proto.pasted_text_stem() == "tool"


def test_a_failed_share_says_import_not_paste(
    proto: ui.Prototype,
    app: toga.App,
    docs: Path,
    tmp_path_factory: pytest.TempPathFactory,
    answers: dict,
) -> None:
    source = tmp_path_factory.mktemp("shared") / "gone.py"
    source.write_text("1")
    run(app, proto.receive_shared(clipboard.File(source)))
    source.unlink()
    run(app, proto._do_import())
    (title, message, *_rest) = proto.dialogs[-1]
    assert title == "Shared to MyPyStub"
    assert message.startswith("Couldn't import:")
