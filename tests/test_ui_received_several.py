"""Several files shared to MyPyStub together are previewed one after another."""

import asyncio
from pathlib import Path

import pytest

pytest.importorskip("toga_dummy")

import toga
from togax_jkingok import clipboard

from mypystub import ui
from tests.support_ui import run


@pytest.fixture
def messages(proto: ui.Prototype, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The messages shown."""
    shown: list[str] = []

    async def info(text: str, title: str | None = None) -> None:
        shown.append(text)

    monkeypatch.setattr(proto, "info", info)
    return shown


def share(proto: ui.Prototype, app: toga.App, folder: Path, *names: str) -> None:
    """Share a script of each name together."""
    for name in names:
        (folder / name).write_text(f"print({name!r})\n")
        run(app, proto.receive_shared(clipboard.File(folder / name)))


def previewed(proto: ui.Prototype) -> str | None:
    """The name of the file whose preview is showing."""
    pending = proto._pending_import
    return None if pending is None else Path(pending[1]).name


def test_each_is_previewed_in_turn(
    proto: ui.Prototype,
    app: toga.App,
    docs: Path,
    tmp_path_factory: pytest.TempPathFactory,
    messages: list[str],
) -> None:
    share(proto, app, tmp_path_factory.mktemp("shared"), "1.py", "2.py", "3.py")
    assert previewed(proto) == "1.py"
    run(app, proto._do_import())
    run(app, asyncio.sleep(0))
    assert previewed(proto) == "2.py"
    proto.cancel_import()  # declining one still offers the next
    run(app, asyncio.sleep(0))
    assert previewed(proto) == "3.py"
    run(app, proto._do_import())
    run(app, asyncio.sleep(0))
    assert previewed(proto) is None
    assert proto.screen_bases == []
    assert messages == ["Added 1.py.", "Added 3.py."]
    assert (docs / "1.py").exists() and (docs / "3.py").exists()
    assert not (docs / "2.py").exists()


def test_one_that_fails_does_not_hold_up_the_next(
    proto: ui.Prototype,
    app: toga.App,
    docs: Path,
    tmp_path_factory: pytest.TempPathFactory,
    messages: list[str],
) -> None:
    folder = tmp_path_factory.mktemp("shared")
    share(proto, app, folder, "gone.py", "next.py")
    (folder / "gone.py").unlink()
    run(app, proto._do_import())
    run(app, asyncio.sleep(0))
    assert previewed(proto) == "next.py"
