"""Share to MyPyStub: something shared again is a new version, not a copy.

Skipped where toga_dummy isn't installed, such as on device.
"""

import os
import zipfile
from collections.abc import Iterator
from pathlib import Path

import pytest

pytest.importorskip("toga_dummy")
os.environ["TOGA_BACKEND"] = "toga_dummy"

import toga
from togax_jkingok import incoming

from mypystub import ui, versions
from tests.support_ui import run


@pytest.fixture(autouse=True)
def no_handler() -> Iterator[None]:
    incoming._pending.clear()
    yield
    incoming.on_receive(None)
    incoming._pending.clear()


@pytest.mark.parametrize("leftover", [True, False])
def test_a_zip_shared_again_is_a_new_version(
    proto: ui.Prototype,
    app: toga.App,
    docs: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    leftover: bool,
) -> None:
    """Also beside a copy an earlier build left in iOS's Inbox."""

    async def info(text: str, title: str | None = None) -> None:
        pass

    monkeypatch.setattr(proto, "info", info)
    documents = tmp_path / "container"
    inbox = documents / "Inbox"
    inbox.mkdir(parents=True)
    if leftover:
        (inbox / "tool.zip").write_bytes(b"from an earlier build")
    for text in ("one", "two"):
        # iOS numbers a copy whose name is taken
        name = "tool-2.zip" if (inbox / "tool.zip").exists() else "tool.zip"
        with zipfile.ZipFile(inbox / name, "w") as archive:
            archive.writestr("main.py", text)
            archive.writestr("helper.py", "")
        item = incoming.item_for_url(
            (inbox / name).as_uri(), tmp_path / "received", documents
        )
        assert item is not None
        run(app, proto.receive_shared(item))
        run(app, proto._do_import())
    assert (docs / "tool" / "main.py").read_text() == "two"
    assert len(versions.list_backups(docs / "tool")) == 1
    assert not (docs / "tool-2").exists()
