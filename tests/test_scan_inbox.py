"""iOS's Documents/Inbox isn't in the List, or in a folder's counts."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from mypystub import inbox, scan


@pytest.fixture(autouse=True)
def nothing_hidden() -> Iterator[None]:
    yield
    inbox.hide_in(Path(), "linux")


@pytest.fixture
def documents(tmp_path: Path) -> Path:
    """Documents, with an Inbox and a folder that has one of its own."""
    folder = tmp_path / "Documents"
    (folder / "Inbox").mkdir(parents=True)
    (folder / "Inbox" / "tool.zip").write_bytes(b"")
    (folder / "mail" / "Inbox").mkdir(parents=True)
    return folder


def titles(folder: Path) -> list[str]:
    return [str(row["title"]) for row in scan.scan_all_prototypes(folder)]


def test_the_inbox_is_hidden_on_ios(documents: Path) -> None:
    inbox.hide_in(documents, "ios")
    assert titles(documents) == ["mail"]
    assert scan.folder_summary(documents) == "1 subfolder"


def test_only_the_one_at_the_top_is_hidden(documents: Path) -> None:
    inbox.hide_in(documents, "ios")
    assert titles(documents / "mail") == ["Inbox"]


def test_elsewhere_it_is_the_users_own(documents: Path) -> None:
    inbox.hide_in(documents, "android")
    assert titles(documents) == ["Inbox", "mail"]


def test_it_is_hidden_through_a_link(documents: Path, tmp_path: Path) -> None:
    """iOS gives both /var/mobile and /private/var/mobile."""
    link = tmp_path / "linked"
    link.symlink_to(documents)
    inbox.hide_in(link, "ios")
    assert titles(documents) == ["mail"]
