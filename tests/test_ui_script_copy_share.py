"""A finished Script tab with something in it offers Copy and Share."""

import sys
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("toga_dummy")

import toga

from mypystub import native, share_items, ui, ui_helpers, ui_output, ui_web
from mypystub.web_console import Message
from tests.support_ui import press, run_to_end, tap, wait_for

BOTH_STREAMS = "import sys\nprint('out')\nprint('err', file=sys.stderr)\n"


@pytest.fixture(params=[False, True], ids=["regular", "console"])
def either(request: Any, proto: ui.Prototype, config: Path) -> ui.Prototype:
    """The launcher with the usual output, and with the Experimental Console."""
    if request.param:
        pytest.importorskip("toga_console")
    proto.set_experimental_console(request.param)
    return proto


@pytest.fixture
def copied(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """What was put on the clipboard."""
    texts: list[str] = []
    monkeypatch.setattr(
        ui_output.clipboard, "write_text", lambda t: texts.append(t) or True
    )
    return texts


def offered(proto: ui.Prototype) -> bool:
    return proto.output_actions.style.display == "pack"


def test_copy_has_the_output_and_the_errors(
    either: ui.Prototype,
    app: toga.App,
    docs: Path,
    monkeypatch: pytest.MonkeyPatch,
    copied: list[str],
    messages: list[tuple],
) -> None:
    assert not offered(either)
    run_to_end(either, app, docs, BOTH_STREAMS, monkeypatch)
    assert offered(either)
    press(app, either.output_copy)
    assert "out\n" in copied[0] and "err\n" in copied[0]
    assert copied[0] == either.output_text()
    assert messages == [("Copy Output", "The output is on the clipboard.")]


def test_share_sends_a_text_file_named_for_the_script(
    either: ui.Prototype,
    app: toga.App,
    docs: Path,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    shared: list[Path] = []
    monkeypatch.setattr(either, "cache_path", tmp_path / "cache")
    monkeypatch.setattr(
        ui_output, "open_share_sheet", lambda w, path: shared.append(path) or True
    )
    run_to_end(either, app, docs, "print('héllo')\n", monkeypatch)
    press(app, either.output_share)
    assert shared[0].name.startswith("case output 2") and shared[0].suffix == ".txt"
    assert shared[0].read_text(encoding="utf-8") == "héllo\n"


def test_they_stay_away_while_a_script_runs_and_asks(
    either: ui.Prototype, app: toga.App, docs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Also after an earlier run that had offered them."""
    run_to_end(either, app, docs, "print('first')\n", monkeypatch)
    assert offered(either)
    (docs / "case.py").write_text("print('hi')\nprint(input('Name? '))\n")
    either.reload_menu(either.script_list)
    tap(either, "case", monkeypatch, app)
    shown: Any = either.script_output.children[0]
    if either.experimental_console:
        wait_for(app, lambda: "Name? " in shown.value)
        assert not offered(either)
        shown.type("Sam\n")
    else:
        wait_for(app, lambda: either.input_box.parent is not None)
        assert not offered(either)
        either.input_text.value = "Sam"
        either.input_text.on_confirm()  # type: ignore[misc]
    wait_for(app, lambda: either.ended_run == either.run_id)
    assert offered(either) and "first" not in either.output_text()


def test_nothing_to_offer_without_output(
    either: ui.Prototype, app: toga.App, docs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_to_end(either, app, docs, "print('something')\n", monkeypatch)
    run_to_end(either, app, docs, "x = 1\n", monkeypatch)
    assert not offered(either)


def test_a_failed_run_offers_its_output(
    either: ui.Prototype, app: toga.App, docs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_to_end(either, app, docs, "print('so far')\n1 / 0\n", monkeypatch)
    assert offered(either) and "so far" in either.output_text()


def test_native_mode_swaps_stop_for_them(
    either: ui.Prototype, app: toga.App, docs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ui.Prototype, "native_mode", property(lambda self: True))
    monkeypatch.setattr(native, "ensure_venv", lambda cache: Path(sys.executable))
    (docs / "case.py").write_text(
        "import time\nprint('started', flush=True)\ntime.sleep(60)\n"
    )
    either.reload_menu(either.script_list)
    tap(either, "case", monkeypatch, app)
    wait_for(app, lambda: "started" in either.output_text())
    assert either.stop_button.style.display == "pack" and not offered(either)
    press(app, either.stop_button)
    wait_for(app, lambda: either.ended_run == either.run_id > 0)
    assert either.stop_button.style.display == "none" and offered(either)


def test_a_closed_web_app_offers_its_console(either: ui.Prototype) -> None:
    either.running = False
    view: Any = object()
    console = ui_web._Console(either, view, inline=True)
    console.start("Page")
    console.show("Page", Message("log", "dealt"))
    assert not offered(either)
    console.stop()
    assert offered(either) and "dealt" in either.output_text()
    assert either.output_title == "Page"


def test_a_title_no_file_can_have(tmp_path: Path) -> None:
    first = share_items.output_file("1", tmp_path, 'a/b: "c"?')
    assert first.name.startswith("a b c output 2")
    second = share_items.output_file("2", tmp_path, "")
    assert second.name.startswith("output 2") and not first.exists()


def test_the_symbols_are_the_logs_tabs() -> None:
    assert (ui.LOG_COPY, ui.LOG_SHARE) == (
        ui_helpers.COPY_SYMBOL,
        ui_helpers.SHARE_SYMBOL,
    )
