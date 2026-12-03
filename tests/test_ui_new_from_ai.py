"""New › From AI: copies a prompt that has the skill's address and the request (#364).

Skipped where toga_dummy isn't installed, such as on device.
"""

import pytest

pytest.importorskip("toga_dummy")

from mypystub import ai_prompt, skills_folder, ui
from tests.support_ui import run


def test_the_prompt_names_the_skill_and_the_request() -> None:
    text = ai_prompt.build_prompt("  a tip   calculator\n")
    assert ai_prompt.SKILL_URL in text
    assert "mypystub-script/SKILL.md" in text
    assert text.endswith("What it should do: a tip calculator")


def test_the_prompt_asks_for_html_alone_for_a_page() -> None:
    assert "give the HTML alone" in ai_prompt.build_prompt("a page")


def test_without_a_request_the_agent_asks() -> None:
    text = ai_prompt.build_prompt("   ")
    assert text.endswith("First ask me what it should do.")
    assert "What it should do:" not in text


def test_an_empty_request_still_copies_a_prompt(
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
    proto.ai_request.value = "   "
    run(app, proto.copy_ai_prompt())
    assert copied == [ai_prompt.build_prompt("")]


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


def test_the_bundled_skill_is_the_script_skill() -> None:
    skill = ai_prompt.bundled_skill()
    assert skill is not None
    assert skill.startswith("---\nname: mypystub-script")


def test_a_link_checked_out_as_text_is_no_skill(monkeypatch, tmp_path) -> None:
    folder = tmp_path / "resources" / "skills" / "mypystub-script"
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text("../../../../../skills/mypystub-script/SKILL.md")
    monkeypatch.setattr(skills_folder.resources, "files", lambda _: tmp_path)
    assert ai_prompt.bundled_skill() is None


def test_the_skill_can_go_in_the_prompt() -> None:
    text = ai_prompt.build_prompt("a timer", "SKILL TEXT")
    assert ai_prompt.SKILL_URL not in text
    assert "<skill>\nSKILL TEXT\n</skill>" in text
    assert "What it should do: a timer" in text


def test_the_switch_puts_the_bundled_skill_in(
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
    assert proto.ai_include_skill.enabled and not proto.ai_include_skill.value
    proto.ai_request.value = "a timer"
    proto.ai_include_skill.value = True
    run(app, proto.copy_ai_prompt())
    assert copied == [ai_prompt.build_prompt("a timer", ai_prompt.bundled_skill())]
