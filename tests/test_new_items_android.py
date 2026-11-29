"""New works when the templates' ``.py`` files aren't on disk (Android).

Chaquopy keeps the app's Python files inside the APK and extracts only the
others, so New reads the templates through importlib.resources. Here they come
from a zip, as they do there, and the on-disk folder lacks its ``.py`` files.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from mypystub import new_items


def zip_templates(tmp_path: Path) -> zipfile.Path:
    """The bundled templates in a zip, links followed as Briefcase does."""
    archive = tmp_path / "app.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        for path in sorted(new_items.TEMPLATES.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                name = path.relative_to(new_items.TEMPLATES).as_posix()
                bundle.writestr(f"templates/{name}", path.read_bytes())
    return zipfile.Path(archive, "templates/")


@pytest.fixture
def zipped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> zipfile.Path:
    """New reads the templates from a zip, and their folder doesn't exist."""
    source = zip_templates(tmp_path)
    monkeypatch.setattr(new_items, "template_source", lambda: source)
    monkeypatch.setattr(new_items, "TEMPLATES", tmp_path / "missing")
    monkeypatch.setattr(new_items, "PROJECT_TEMPLATE", tmp_path / "missing")
    return source


def files_under(root: Path) -> dict[str, bytes]:
    """Every file under `root`, by relative path."""
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in root.rglob("*")
        if p.is_file()
    }


def test_a_script_comes_from_the_zipped_template(
    zipped: zipfile.Path, tmp_path: Path
) -> None:
    folder = tmp_path / "docs"
    folder.mkdir()
    made = new_items.create_script(folder, "Hello There", "Says hello")
    text = made.read_text(encoding="utf-8")
    assert made.name == "hello_there.py"
    assert "Hello There: Says hello" in text
    assert "def main(" in text


def test_a_project_from_the_zip_matches_one_from_disk(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from_disk = tmp_path / "disk"
    from_disk.mkdir()
    expected = files_under(new_items.create_project(from_disk, "My App"))
    monkeypatch.setattr(new_items, "template_source", lambda: zip_templates(tmp_path))
    from_zip = tmp_path / "zip"
    from_zip.mkdir()
    made = files_under(new_items.create_project(from_zip, "My App"))
    assert made == expected
    assert "src/my_app/app.py" in made
    assert "/assets/icons" in made[".gitignore"].decode()
    assert "gitignore" not in made


def test_the_template_stores_no_gitignore_with_a_dot() -> None:
    # The Android build leaves .gitignore out of the APK, so New adds the dot
    assert not (new_items.PROJECT_TEMPLATE / ".gitignore").exists()
    assert (new_items.PROJECT_TEMPLATE / "gitignore").is_file()


def test_copy_template_skips_caches(tmp_path: Path) -> None:
    source = tmp_path / "source"
    (source / "pkg" / "__pycache__").mkdir(parents=True)
    (source / "pkg" / "__pycache__" / "mod.cpython-315.pyc").write_bytes(b"x")
    (source / "pkg" / "stray.pyc").write_bytes(b"x")
    (source / ".DS_Store").write_bytes(b"x")
    (source / "pkg" / "mod.py").write_text("x = 1\n")
    new_items.copy_template(source, tmp_path / "dest")
    assert files_under(tmp_path / "dest") == {"pkg/mod.py": b"x = 1\n"}
