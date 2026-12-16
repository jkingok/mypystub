"""Setup's "Show all folders in Files" switch, and what the provider shows."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from mypystub import android_files_root
from tests.support_android_prefs import Prefs

PROVIDER = (
    Path(__file__).resolve().parent.parent
    / "assets/android/java/au/id/jking/mypystub/AppDocumentsProvider.java"
)


class Resolver:
    def __init__(self) -> None:
        self.changed: list[str] = []

    def notifyChange(self, uri: str, observer: Any) -> None:
        self.changed.append(uri)


class Contract:
    @staticmethod
    def buildRootsUri(authority: str) -> str:
        return f"content://{authority}/root"

    @staticmethod
    def buildChildDocumentsUri(authority: str, document: str) -> str:
        return f"content://{authority}/document/{document}/children"


def android(prefs: Prefs, resolver: Resolver) -> Any:
    activity = type(
        "Activity",
        (),
        {
            "getSharedPreferences": lambda self, n, m: prefs.opener(n, m),
            "getPackageName": lambda self: "au.id.jking.mypystub",
            "getContentResolver": lambda self: resolver,
        },
    )()
    classes = {
        "org.beeware.android.MainActivity": type("M", (), {"singletonThis": activity}),
        "android.provider.DocumentsContract": Contract,
    }
    return classes.__getitem__


def test_files_shows_the_data_folder_by_default() -> None:
    jclass = android(prefs := Prefs(), Resolver())
    assert android_files_root.show_all(jclass) is False
    assert prefs.names == [("files_provider", 0)]  # Context.MODE_PRIVATE


def test_the_switch_is_committed_and_files_is_told() -> None:
    prefs, resolver = Prefs(), Resolver()
    jclass = android(prefs, resolver)
    android_files_root.set_show_all(jclass, True)
    assert prefs.values == {"show_all_folders": True}
    assert prefs.commits == 1  # written before Files asks again
    assert android_files_root.show_all(jclass) is True
    assert resolver.changed == [
        "content://au.id.jking.mypystub.documents/root",
        "content://au.id.jking.mypystub.documents/document/root/children",
    ]
    android_files_root.set_show_all(jclass, False)
    assert android_files_root.show_all(jclass) is False


def test_the_folder_shown_follows_the_switch(tmp_path: Path) -> None:
    assert android_files_root.visible_folder(tmp_path, True) == tmp_path
    assert android_files_root.visible_folder(tmp_path, False) == tmp_path / "data"


def test_the_names_match_the_provider() -> None:
    java = PROVIDER.read_text(encoding="utf-8")
    assert f'PREFS_NAME = "{android_files_root.PREFS_NAME}"' in java
    assert f'SHOW_ALL_KEY = "{android_files_root.SHOW_ALL_KEY}"' in java
    assert f'DATA_FOLDER = "{android_files_root.DATA_FOLDER}"' in java
    assert f'ROOT_DOC_ID = "{android_files_root.ROOT_DOCUMENT}"' in java
    assert "Context.MODE_PRIVATE" in java
    assert "getBoolean(SHOW_ALL_KEY, false)" in java  # the same default


def test_the_switch_is_offered_only_on_android(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert android_files_root.available("android")
    assert not android_files_root.available("ios")
    assert not android_files_root.available("darwin")
    assert not android_files_root.available("linux")
    monkeypatch.setattr(android_files_root.sys, "platform", "android")
    assert android_files_root.available()


def test_without_chaquopy_it_is_off_and_changes_nothing() -> None:
    assert android_files_root.current() is False
    android_files_root.change(True)  # nothing to save, and no error
    assert android_files_root.current() is False


def test_the_provider_root_id_does_not_follow_the_switch() -> None:
    """Files remembers the root's ID; changing it with the switch broke Files."""
    java = PROVIDER.read_text(encoding="utf-8")
    assert "row.add(Root.COLUMN_DOCUMENT_ID, ROOT_DOC_ID);" in java
    assert "rootDocId" not in java


def test_setup_still_opens_if_the_switch_cant_be_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(name: str) -> Any:
        raise RuntimeError("no Activity yet")

    monkeypatch.setattr(android_files_root, "_jclass", lambda: broken)
    assert android_files_root.current() is False
