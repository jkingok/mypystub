"""New › From AI: the chosen skill is what the prompt follows and Share gives (#383)."""

from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("toga_dummy")

from mypystub import ai_prompt, skills_folder, ui, ui_actions
from tests.support_ui import run


@pytest.fixture
def screen(proto: ui.Prototype, app: Any, monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    """From AI opened, with the clipboard and the messages recorded."""
    seen: list[Any] = []
    monkeypatch.setattr(
        "mypystub.ui_actions.clipboard.write_text", lambda t: seen.append(t) or True
    )

    async def info(text: str, title: str | None = None) -> None:
        seen.append(("info", text))

    monkeypatch.setattr(proto, "info", info)
    run(app, proto.handle_new_from_ai())
    return seen


def test_the_prompt_follows_the_chosen_skill(
    proto: ui.Prototype, app: Any, screen: list[Any]
) -> None:
    proto.ai_skill_choice.value = skills_folder.APP.label
    proto.ai_request.value = "a notes app"
    run(app, proto.copy_ai_prompt())
    prompt = screen[0]
    assert prompt == ai_prompt.build_prompt("a notes app", skill=skills_folder.APP)
    assert skills_folder.APP.url in prompt


def test_the_switch_includes_the_chosen_skill(
    proto: ui.Prototype, app: Any, screen: list[Any]
) -> None:
    proto.ai_skill_choice.value = skills_folder.APP.label
    proto.ai_include_skill.value = True
    run(app, proto.copy_ai_prompt())
    prompt = screen[0]
    assert "Follow the MyPyStub app skill below exactly." in prompt
    assert "name: mypystub-app" in prompt


def test_share_gives_the_chosen_skills_file(
    proto: ui.Prototype, app: Any, screen: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    shared: list[Path] = []
    monkeypatch.setattr(
        ui_actions, "open_share_sheet", lambda w, path: shared.append(path) or True
    )
    proto.ai_skill_choice.value = skills_folder.APP.label
    run(app, proto.share_ai_skill())
    folder = Path(proto.data_path) / skills_folder.FOLDER
    assert shared == [folder / "mypystub-app" / "SKILL.md"]


def test_nowhere_to_share_is_said(
    proto: ui.Prototype, app: Any, screen: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ui_actions, "open_share_sheet", lambda w, path: False)
    run(app, proto.share_ai_skill())
    assert ("info", "This device has nowhere to share it.") in screen
