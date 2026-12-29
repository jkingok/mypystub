"""A script's Back and share handlers last for its run only."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from togax_jkingok import back, clipboard, incoming

from mypystub import run_handlers, runner

SCRIPT = """\
from togax_jkingok import back, clipboard, incoming
got = []
back.add_handler(object(), lambda: True, lambda: got.append("back") or True)
incoming.on_receive(got.append)
incoming.receive(clipboard.Text("during"))
{end}
"""


@pytest.fixture
def launcher(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[object]]:
    """What reaches the launcher's own handlers."""
    got: list[object] = []
    monkeypatch.setattr(back, "_handlers", [])
    monkeypatch.setattr(back, "_app", None)
    incoming._pending.clear()
    back.add_handler(object(), lambda: True, lambda: got.append("back") or True)
    incoming.on_receive(got.append)
    yield got
    incoming.on_receive(None)
    incoming._pending.clear()


def context(folder: Path, end: str = "") -> runner.RunContext:
    script = folder / "listens.py"
    script.write_text(SCRIPT.format(end=end))
    return runner.RunContext(runner.target_for(script, folder))


@pytest.mark.parametrize("end", ["", "raise ValueError('stopped early')"])
def test_a_scripts_handlers_end_with_its_run(
    launcher: list[object], tmp_path: Path, end: str
) -> None:
    after = clipboard.Text("after")
    with context(tmp_path, end) as run:
        if end:
            with pytest.raises(ValueError):
                run.run()
        else:
            got = run.run()["got"]
            back.go_back()
            assert got == [clipboard.Text("during"), "back"]
    assert launcher == []
    back.go_back()
    incoming.receive(after)
    assert launcher == ["back", after]


def test_a_launcher_built_again_during_a_run_keeps_its_own(
    launcher: list[object], tmp_path: Path
) -> None:
    """Android made a new Activity: the run's snapshot is of the old launcher."""
    new: list[object] = []
    with context(tmp_path) as run:
        run.run()
        run_handlers.launcher_rebuilt()
        incoming.on_receive(new.append)
    incoming.receive(clipboard.Text("after"))
    assert new == [clipboard.Text("after")]
    assert launcher == []
