"""A script and a page with the same name aren't given their name twice (#372)."""

from pathlib import Path

from mypystub import scan


def test_same_name_different_kinds_keeps_the_plain_title(tmp_path: Path) -> None:
    (tmp_path / "Klondike Solitaire.py").write_text('"""A card game."""\n')
    (tmp_path / "Klondike Solitaire.html").write_text("<p>cards</p>")
    rows = scan.scan_all_prototypes(tmp_path)
    assert [r["title"] for r in rows] == ["Klondike Solitaire", "Klondike Solitaire"]
    assert {r["kind"] for r in rows} == {"script", "web"}


def test_different_names_still_get_told_apart(tmp_path: Path) -> None:
    (tmp_path / "game_v1.html").write_text("<title>Game</title>")
    (tmp_path / "game_v2.html").write_text("<title>Game</title>")
    rows = scan.scan_all_prototypes(tmp_path)
    assert sorted(r["title"] for r in rows) == ["Game (v1)", "Game (v2)"]
