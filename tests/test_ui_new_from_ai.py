"""New › From AI: copies a prompt that has the skill's address and the request (#364).

Skipped where toga_dummy isn't installed, such as on device.
"""

import pytest

pytest.importorskip("toga_dummy")

from mypystub import ai_prompt, ui
from tests.support_ui import run


def test_the_prompt_names_the_skill_and_the_request() -> None:
    text = ai_prompt.build_prompt("  a tip   calculator\n")
    assert ai_prompt.SKILL_URL in text
    assert "mypystub-script/SKILL.md" in text
    assert text.endswith("What it should do: a tip calculator")


def test_the_prompt_asks_for_html_alone_for_a_page() -> None:
    assert "give the HTML alone" in ai_prompt.build_prompt("a page")


def test_an_empty_request_copies_nothing(proto: ui.Prototype, app, monkeypatch) -> None:
    copied: list[str] = []
    messages: list[str] = []
    monkeypatch.setattr(
        "mypystub.ui_actions.clipboard.write_text", lambda t: copied.append(t) or True
    )

    async def info(text: str, title: str | None = None) -> None:
        messages.append(text)

    monkeypatch.setattr(proto, "info", info)
    run(app, proto.handle_new_from_ai())
    proto.ai_request.value = "   "
    run(app, proto.copy_ai_prompt())
    assert copied == [] and messages == ["Say what it should do first."]


def test_a_request_is_copied_as_the_prompt(
    proto: ui.Prototype, app, monkeypatch
) -> None:
    copied: list[str] = []
    monkeypatch.setattr(
        "mypystub.ui_actions.clipboard.write_text", lambda t: copied.append(t) or True
    )

    async def info(text: str, title: str | None = None) -> None:
        pass

    monkeypatch.setattr(proto, "info", info)
    run(app, proto.handle_new_from_ai())
    proto.ai_request.value = "a colour picker"
    run(app, proto.copy_ai_prompt())
    assert copied == [ai_prompt.build_prompt("a colour picker")]
