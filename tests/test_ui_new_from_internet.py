"""New › From Internet, and the updates it offers when something is run.

Skipped where toga_dummy isn't installed, such as on device.
"""

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx2
import pytest

pytest.importorskip("toga_dummy")

import toga
from togax_jkingok import clipboard

from mypystub import ui, versions
from tests.support_origins import NEW, OLD, Internet
from tests.support_ui import row, run, tap, titles, wait_for

URL = "https://github.com/o/tool"


@pytest.fixture
def net(proto: ui.Prototype, config: Path, monkeypatch: pytest.MonkeyPatch) -> Internet:
    """A launcher that reaches only a pretend internet."""
    internet = Internet()
    monkeypatch.setattr(proto, "origin_client", internet.client)
    return internet


@pytest.fixture
def said(proto: ui.Prototype, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Dialogs shown, and `yes`, the answer to every question."""
    state = SimpleNamespace(info=[], asked=[], yes=True)

    async def info(text: str, title: str | None = None) -> None:
        state.info.append(text)

    async def ask(title: str, text: str) -> bool:
        state.asked.append(text)
        return state.yes

    monkeypatch.setattr(proto, "info", info)
    monkeypatch.setattr(proto, "ask", ask)
    return state


def add(proto: ui.Prototype, app: toga.App, url: str = URL, name: str = "") -> None:
    """New › From Internet › Preview › Add."""
    run(app, proto.handle_new())
    proto.new_name.value = name  # type: ignore[union-attr]
    proto.handle_new_from_internet()
    proto.internet_url.value = url  # type: ignore[union-attr]
    run(app, proto.find_on_internet())
    assert proto.arrival is not None
    run(app, proto.add_arrival())
    assert app.main_window.content is proto.tabs


def tap_and_wait(
    proto: ui.Prototype, app: toga.App, title: str, monkeypatch: pytest.MonkeyPatch
) -> str:
    """Run the row titled `title` to its end; what it printed."""
    before = proto.run_id
    tap(proto, title, monkeypatch, app)
    wait_for(app, lambda: proto.run_id > before and proto.ended_run == proto.run_id)
    return str(proto.print_text.value)


def test_a_repository_is_added_and_followed(
    proto: ui.Prototype, app: toga.App, docs: Path, net: Internet, said: Any
) -> None:
    add(proto, app)
    assert (docs / "tool" / "main.py").read_text() == "print('one')\n"
    origin = proto.origin_store().origins["tool"]
    assert (origin.version, origin.url) == (OLD, f"git+{URL}")
    assert "tool" in titles(proto) and said.info[0].startswith("Added tool.")


def test_a_typed_name_is_used_and_what_was_there_is_kept(
    proto: ui.Prototype, app: toga.App, docs: Path, net: Internet, said: Any
) -> None:
    (docs / "mine").mkdir()
    (docs / "mine" / "old.py").write_text("1")
    add(proto, app, name="mine")
    assert not (docs / "mine" / "old.py").exists()
    assert len(versions.list_backups(docs / "mine")) == 1
    assert set(proto.origin_store().origins) == {"mine"}


def test_a_problem_keeps_the_screen_and_its_typing(
    proto: ui.Prototype, app: toga.App, docs: Path, net: Internet, said: Any
) -> None:
    proto.open_internet("https://github.com/o/private")
    run(app, proto.find_on_internet())
    assert "Private" in said.info[0] and proto.internet_url is not None
    assert proto.internet_button is not None and proto.internet_button.enabled
    proto.internet_url.value = URL
    run(app, proto.find_on_internet())
    proto.cancel_arrival()
    proto.close_internet()
    assert app.main_window.content is proto.tabs
    assert not (docs / "tool").exists() and not proto.origin_store().origins


@pytest.mark.parametrize("shared", [False, True])
def test_a_lone_url_pasted_or_shared_is_looked_up(
    shared: bool, proto: ui.Prototype, app: toga.App, docs: Path, net: Any, said: Any
) -> None:
    item = clipboard.Text(f"{URL}\n")
    if shared:
        proto.on_shared(item)
    else:
        proto.preview_item(item)
    wait_for(app, lambda: proto.arrival is not None)
    run(app, proto.add_arrival())
    assert (docs / "tool").is_dir() and app.main_window.content is proto.tabs
    assert not proto.busy_for_shared() and not proto._handling_shared


def test_text_that_only_has_a_url_in_it_is_pasted_as_text(
    proto: ui.Prototype, net: Internet
) -> None:
    proto.preview_item(clipboard.Text(f"import x  # {URL}\nprint(x)\n"))
    assert proto.internet_url is None and proto._pending_import is not None
    proto.cancel_import()


def test_running_offers_the_newer_version_and_runs_it(
    proto: ui.Prototype,
    app: toga.App,
    docs: Path,
    net: Internet,
    said: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    url = "https://x.org/hello.py"
    net.pages[url] = httpx2.Response(200, content=b"print('one')")
    add(proto, app, url)
    assert "one" in tap_and_wait(proto, app, "hello", monkeypatch)
    assert not said.asked
    net.pages[url] = httpx2.Response(200, content=b"print('two')")
    said.yes = False
    assert "one" in tap_and_wait(proto, app, "hello", monkeypatch)
    assert "one" in tap_and_wait(proto, app, "hello", monkeypatch)
    assert len(said.asked) == 1  # No is remembered for that version
    net.pages[url] = httpx2.Response(200, content=b"print('three')")
    said.yes = True
    assert "three" in tap_and_wait(proto, app, "hello", monkeypatch)
    assert len(versions.list_backups(docs / "hello.py")) == 1
    net.down = True
    assert "three" in tap_and_wait(proto, app, "hello", monkeypatch)
    assert not proto.dialogs  # type: ignore[attr-defined]


def test_a_slow_answer_does_not_hold_up_the_run(
    proto: ui.Prototype,
    app: toga.App,
    net: Internet,
    said: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    url = "https://x.org/hello.py"
    net.pages[url] = httpx2.Response(200, content=b"print('one')")
    add(proto, app, url)

    async def never(*args: Any) -> None:
        await asyncio.sleep(60)

    monkeypatch.setattr(proto, "online", never)
    monkeypatch.setattr("mypystub.ui_updates.LAUNCH_CHECK_SECONDS", 0.01)
    assert "one" in tap_and_wait(proto, app, "hello", monkeypatch)


def test_a_script_in_a_followed_folder_updates_the_folder(
    proto: ui.Prototype,
    app: toga.App,
    docs: Path,
    net: Internet,
    said: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    add(proto, app)
    (docs / "tool" / "conf.txt").write_text("mine")
    (docs / "tool" / "saved.txt").write_text("saved")
    net.move_on(main_py="print('two')", conf_txt="new")
    tap(proto, "tool", monkeypatch, app)
    assert "two" in tap_and_wait(proto, app, "main", monkeypatch)
    assert "replaces your changes to conf.txt" in said.asked[0]
    assert "Your own saved.txt stays" in said.asked[0]
    assert (docs / "tool" / "conf.txt").read_text() == "new"
    assert (docs / "tool" / "saved.txt").read_text() == "saved"
    assert proto.origin_store().origins["tool"].version == NEW


def test_an_update_without_what_was_run_says_so(
    proto: ui.Prototype,
    app: toga.App,
    net: Internet,
    said: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    add(proto, app)
    net.move_on(other_py="1")
    tap(proto, "tool", monkeypatch, app)
    tap(proto, "main", monkeypatch, app)
    assert "isn't in the new version" in said.info[-1] and not proto.running


def test_setup_shows_where_it_came_from(
    proto: ui.Prototype, app: toga.App, docs: Path, net: Internet, said: Any
) -> None:
    add(proto, app)
    assert proto.origin_section(row(proto, "top")) is None
    section = proto.origin_section(row(proto, "tool"))
    assert section is not None and section.version.text == "Version aaaaaaa"
    run(app, section.handle_check())
    assert "newest version" in said.info[-1]
    net.move_on(main_py="print('two')")
    section.switch.value = False
    assert not proto.origin_store().origins["tool"].check
    run(app, section.handle_check())  # asked for, so the switch doesn't matter
    assert section.version.text == "Version bbbbbbb"
    assert not proto.origin_store().origins["tool"].check
    net.down = True
    run(app, section.handle_check())
    assert "offline" in proto.dialogs[-1][1]  # type: ignore[attr-defined]
    run(app, section.stop())
    assert not proto.origin_store().origins and (docs / "tool").is_dir()
    form = proto.open_run_with(row(proto, "top"))
    assert form.origin is None


def test_something_new_is_not_taken_for_what_was_followed(
    proto: ui.Prototype, app: toga.App, docs: Path, net: Internet, said: Any
) -> None:
    url = "https://x.org/hello.py"
    net.pages[url] = httpx2.Response(200, content=b"print('one')")
    add(proto, app, url)
    (docs / "hello.py").unlink()
    run(app, proto.handle_new())
    proto.new_name.value = "hello"  # type: ignore[union-attr]
    run(app, proto.create_new_script())
    run(app, proto.make_new_script())
    proto.pop_screen()
    assert not proto.origin_store().origins
