"""What New › From Internet accepts, remembers, and does with local changes."""

from datetime import datetime
from pathlib import Path, PurePosixPath

import pytest

from mypystub import origins as o
from mypystub import versions


@pytest.mark.parametrize(
    ("typed", "kind", "url", "name"),
    [
        ("https://github.com/o/r", "git", "git+https://github.com/o/r", "r"),
        ("github.com/o/r/", "git", "git+https://github.com/o/r", "r"),
        (
            "https://github.com/o/r/tree/feature/x",
            "git",
            "git+https://github.com/o/r@feature/x",
            "r",
        ),
        (
            "https://github.com/o/r/archive/refs/heads/main.zip",
            "git",
            "git+https://github.com/o/r@main",
            "r",
        ),
        (
            "https://github.com/o/r/archive/refs/tags/v1.2.tar.gz",
            "git",
            "git+https://github.com/o/r@v1.2",
            "r",
        ),
        (
            "thing @ git+https://gitlab.com/g/s/r.git@v1#subdirectory=apps/thing",
            "git",
            "git+https://gitlab.com/g/s/r.git@v1#subdirectory=apps/thing",
            "thing",
        ),
        (
            "https://github.com/o/r/blob/main/a/tool.py",
            "file",
            "https://github.com/o/r/raw/main/a/tool.py",
            "tool",
        ),
        (
            "https://gitlab.com/o/r/-/blob/main/tool.py",
            "file",
            "https://gitlab.com/o/r/-/raw/main/tool.py",
            "tool",
        ),
        ("https://x.org/a.tar.gz?b=1", "file", "https://x.org/a.tar.gz?b=1", "a"),
        ("My_Pkg", "pypi", "my-pkg", "my-pkg"),
        ("pkg==1.0", "pypi", "pkg==1.0", "pkg"),
        ("https://pypi.org/project/pkg/", "pypi", "pkg", "pkg"),
        ("https://pypi.org/project/pkg/1.0/", "pypi", "pkg==1.0", "pkg"),
    ],
)
def test_what_can_be_typed(typed: str, kind: str, url: str, name: str) -> None:
    assert o.parse(f" {typed} ") == o.Target(kind, url, name)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("typed", "says"),
    [
        ("", "Enter a URL"),
        ("git+ssh://git@github.com/o/r", "SSH"),
        ("git@github.com:o/r.git", "SSH"),
        ("http://x.org/a.py", "https"),
        ("file:///a.py", "https"),
        ("git+https://git.example.org/o/r", "GitHub, GitLab and Bitbucket"),
        ("https://x.org/about", "web page"),
        ("https://token@github.com/o/r", "token"),
        ("pkg>=1", "exact version"),
        ("two words", "isn't a URL"),
    ],
)
def test_what_can_not(typed: str, says: str) -> None:
    with pytest.raises(o.OriginProblem, match=says):
        o.parse(typed)


def test_one_version_is_pinned() -> None:
    assert o.parse("pkg==1").pinned
    assert o.parse(f"git+https://github.com/o/r@{'a' * 40}").pinned
    assert not o.parse("https://github.com/o/r").pinned


def test_the_store_survives_damage_and_finds_the_folder(tmp_path: Path) -> None:
    path = tmp_path / "origins.json"
    path.write_text("{ not json")
    store = o.Store(path)
    assert store.origins == {}
    origin = o.Origin("git", "git+https://github.com/o/r", "r", "a" * 40)
    store.put(PurePosixPath("apps/r"), origin)
    store.change(PurePosixPath("apps/r"), skipped="b")
    again = o.Store(path)
    key, found = again.find(PurePosixPath("apps/r/src/x.py")) or (None, None)
    assert key == PurePosixPath("apps/r") and found is not None
    assert found.skipped == "b" and found.short_version == "aaaaaaa"
    assert again.find(PurePosixPath("apps")) is None
    again.forget(PurePosixPath("apps/r"))
    assert o.Store(path).origins == {}
    path.write_text('{"x": {"nope": 1}, "y": 3}')
    assert o.Store(path).origins == {}


def tree(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    return root


def read(root: Path) -> dict[str, str]:
    return {
        p.relative_to(root).as_posix(): p.read_text()
        for p in root.rglob("*")
        if p.is_file()
    }


def test_an_update_keeps_what_is_the_users(tmp_path: Path) -> None:
    shipped = {"app.py": "1", "gone.py": "1", "conf": "1", "both": "1", "same": "1"}
    item = tree(tmp_path / "docs" / "r", shipped)
    arrived = o.file_hashes(item)
    tree(item, {"conf": "mine", "both": "mine", "data/save.db": "saved"})
    tree(item, {"__pycache__/app.pyc": "x"})
    new = tree(tmp_path / "new", {"app.py": "2", "conf": "1", "both": "2", "same": "1"})
    plan = o.plan_update(o.file_hashes(item), arrived, o.file_hashes(new))
    assert sorted(plan.kept) == ["conf", "data/save.db"]
    assert plan.replaced == ["both"]
    previous = o.install(item, new, arrived, datetime(2026, 12, 30))
    assert read(item) == {
        "app.py": "2",
        "conf": "mine",
        "both": "2",
        "same": "1",
        "data/save.db": "saved",
    }
    assert previous is not None and [previous] == [
        b.path for b in versions.list_backups(item)
    ]
    assert sorted(p.name for p in item.parent.iterdir()) == ["backups", "r"]


def test_a_file_in_the_way_of_a_folder_gives_way(tmp_path: Path) -> None:
    item = tree(tmp_path / "docs" / "r", {"data": "mine", "x/y": "mine"})
    new = tree(tmp_path / "new", {"data/a": "1", "x": "1"})
    o.install(item, new, {})
    assert read(item) == {"data/a": "1", "x": "1"}


def test_without_a_record_everything_is_replaced(tmp_path: Path) -> None:
    item = tree(tmp_path / "docs" / "r", {"old.py": "1"})
    assert o.install(item, tree(tmp_path / "new", {"new.py": "1"})) is not None
    assert read(item) == {"new.py": "1"}


def test_a_script_is_replaced_and_kept_as_a_backup(tmp_path: Path) -> None:
    item = tree(tmp_path / "docs", {"a.py": "1"}) / "a.py"
    new = tree(tmp_path / "new", {"a.py": "2"}) / "a.py"
    previous = o.install(item, new, {"": "x"})
    assert item.read_text() == "2"
    assert previous is not None and previous.read_text() == "1"
