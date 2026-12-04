"""togax_jkingok.incoming: what other apps send the app (the Share Sheet)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from togax_jkingok import clipboard, incoming


@pytest.fixture(autouse=True)
def no_handler() -> Iterator[None]:
    """Each test starts with no handler and nothing waiting."""
    incoming.on_receive(None)
    incoming._pending.clear()
    yield
    incoming.on_receive(None)
    incoming._pending.clear()


def test_a_file_url_is_a_path() -> None:
    url = "file:///private/var/mobile/My%20Scripts/hello%20world.py"
    path = incoming.path_from_url(url)
    assert path == Path("/private/var/mobile/My Scripts/hello world.py")
    assert incoming.path_from_url("https://example.com/a.py") is None


def test_a_file_is_copied_in_with_its_name(tmp_path: Path) -> None:
    source = tmp_path / "elsewhere" / "tool.py"
    source.parent.mkdir()
    source.write_text("print(1)\n")
    item = incoming.copy_in(source, tmp_path / "received")
    assert isinstance(item, clipboard.File)
    assert item.path.name == "tool.py"
    assert item.path.read_text() == "print(1)\n"
    assert item.path.is_relative_to(tmp_path / "received")


def test_a_folder_is_copied_in_whole(tmp_path: Path) -> None:
    source = tmp_path / "elsewhere" / "project"
    (source / "src").mkdir(parents=True)
    (source / "src" / "app.py").write_text("x = 1\n")
    item = incoming.copy_in(source, tmp_path / "received")
    assert isinstance(item, incoming.Folder)
    assert item.path.name == "project"
    assert (item.path / "src" / "app.py").read_text() == "x = 1\n"


def test_two_items_with_one_name_both_arrive(tmp_path: Path) -> None:
    source = tmp_path / "a.py"
    source.write_text("1")
    first = incoming.copy_in(source, tmp_path / "received")
    source.write_text("2")
    second = incoming.copy_in(source, tmp_path / "received")
    assert first.path != second.path
    assert first.path.read_text() == "1"


def test_item_for_url(tmp_path: Path) -> None:
    source = tmp_path / "a.py"
    source.write_text("1")
    item = incoming.item_for_url(source.as_uri(), tmp_path / "received")
    assert isinstance(item, clipboard.File)
    assert incoming.item_for_url("mypystub://x?text=hi", tmp_path) is None
    assert incoming.item_for_url("https://example.com/", tmp_path) is None


def test_a_missing_file_is_an_os_error(tmp_path: Path) -> None:
    with pytest.raises(OSError):
        incoming.item_for_url((tmp_path / "gone.py").as_uri(), tmp_path / "r")


def test_items_wait_for_a_handler_then_arrive_in_order(tmp_path: Path) -> None:
    one, two, three = (clipboard.File(tmp_path / n) for n in ("1", "2", "3"))
    got: list[incoming.Received] = []
    incoming.receive(one)
    incoming.receive(two)
    assert incoming.has_pending()
    incoming.on_receive(got.append)
    assert got == [one, two]
    assert not incoming.has_pending()
    incoming.receive(three)
    assert got[-1] == three
