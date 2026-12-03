"""On iOS, Files is given the folder's real path, links resolved (#384)."""

from pathlib import Path

from mypystub import files_app


def test_a_linked_path_is_given_in_its_real_form(tmp_path: Path) -> None:
    # As on a device, where /var is a link to /private/var
    real = tmp_path / "private" / "var" / "mobile" / "Documents"
    real.mkdir(parents=True)
    (tmp_path / "var").symlink_to(tmp_path / "private" / "var")
    linked = tmp_path / "var" / "mobile" / "Documents"
    url = files_app.ios_files_url(linked)
    assert url == files_app.files_url(real.resolve())
    assert "/private/var/mobile/Documents" in url


def test_a_real_path_is_unchanged(tmp_path: Path) -> None:
    folder = (tmp_path / "Documents").resolve()
    folder.mkdir()
    assert files_app.ios_files_url(folder) == files_app.files_url(folder)
