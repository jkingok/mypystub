"""The data folder's link to the older Documents, and what the List hides (#351)."""

from pathlib import Path

from mypystub import datafolder as d


def test_android_old_folder_is_the_files_folder_above_data(tmp_path: Path) -> None:
    data = tmp_path / "files" / "data"
    assert d.legacy_root("android", data, tmp_path) == tmp_path / "files"


def test_macos_old_folder_is_the_users_documents(tmp_path: Path) -> None:
    data = tmp_path / "Library" / "Application Support" / "app" / "Data"
    assert d.legacy_root("darwin", data, tmp_path) == tmp_path / "Documents"


def test_ios_and_others_have_no_old_folder(tmp_path: Path) -> None:
    assert d.legacy_root("ios", tmp_path / "Documents", tmp_path) is None
    assert d.legacy_root("linux", tmp_path / "data", tmp_path) is None


def test_the_link_points_at_the_old_folder_and_nothing_is_moved(tmp_path: Path) -> None:
    old = tmp_path / "files"
    (old / "scripts").mkdir(parents=True)
    (old / "scripts" / "a.py").write_text("x = 1\n")
    data = old / "data"
    assert d.ensure_link(data, old) is True
    link = data / d.LINK_NAME
    assert link.is_symlink()
    assert (link / "scripts" / "a.py").read_text() == "x = 1\n"  # reachable
    assert (old / "scripts" / "a.py").exists()  # not moved


def test_an_existing_link_is_left_alone(tmp_path: Path) -> None:
    old, other = tmp_path / "old", tmp_path / "other"
    old.mkdir()
    other.mkdir()
    data = tmp_path / "data"
    d.ensure_link(data, old)
    assert d.ensure_link(data, other) is True
    assert (data / d.LINK_NAME).resolve() == old.resolve()


def test_a_missing_old_folder_makes_no_link(tmp_path: Path) -> None:
    assert d.ensure_link(tmp_path / "data", tmp_path / "missing") is False
    assert not (tmp_path / "data").exists()


def test_android_hides_its_own_folders_only_inside_the_old_folder(
    tmp_path: Path,
) -> None:
    old = tmp_path / "files"
    assert d.hidden_names("android", old, old) == d.ANDROID_INTERNAL
    assert d.hidden_names("android", old / "scripts", old) == frozenset()
    assert d.hidden_names("android", tmp_path / "other", old) == frozenset()


def test_macos_hides_only_the_launchers_files_in_documents(tmp_path: Path) -> None:
    docs = tmp_path / "Documents"
    assert d.hidden_names("darwin", docs, docs) == d.MACOS_INTERNAL
    assert "notes.txt" not in d.MACOS_INTERNAL
