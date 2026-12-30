"""The row of buttons above the list: New and Paste.

Each adds something to the folder being browsed. Where nothing can be added
(the top, Examples, inside a project or zipapp) the whole row is hidden, so the
list gets the space (#397); where only some can, the rest are greyed. A button
is added to the row by listing it, with its rule, in ``list_action_buttons``.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import toga
from togax_jkingok import clipboard

from . import ai_prompt, folders, new_items, skills_folder
from .errors import guarded
from .ui_helpers import open_share_sheet
from .ui_internet import InternetMixin


class ActionsMixin(InternetMixin):
    """Buttons that add to the folder the list is showing."""

    def __init__(self, host_app: toga.App, on_done: Callable[[Any], None]) -> None:
        super().__init__(host_app, on_done)
        # A new script, project or folder, from one screen (#146, #398)
        self.new_button = toga.Button("New", on_press=self.handle_new)
        # An icon like its neighbour's, so the two line up (the list's script icon)
        self.add_button_icon(self.new_button, "file-code.png")
        self.new_name: toga.TextInput | None = None
        # The details screen's fields, by name: description, bundle, author
        self.new_details: dict[str, toga.TextInput] = {}
        # Each button on the row, left to right, with the rule for when it works
        self.list_action_buttons: list[tuple[toga.Button, Callable[[], bool]]] = [
            (self.new_button, self.can_add_here),
            (self.paste_button, self.can_add_here),
        ]
        self.list_actions_row: toga.Box | None = None

    def list_actions(self) -> toga.Box:
        """The row above the list: its buttons share the width equally."""
        for button, _ in self.list_action_buttons:
            button.style.flex = 1
            button.style.margin = (0, 4)
        self.list_actions_row = toga.Row(
            children=[button for button, _ in self.list_action_buttons]
        )
        self.update_list_actions()
        return self.list_actions_row

    def can_add_here(self) -> bool:
        """Whether files and folders can be added to what the list shows.

        Only in Documents, or a folder in it. Not at the top (the categories),
        not in Examples (bundled, so read-only), and not inside a project or
        zipapp that has been opened to show its entry points.
        """
        return self.category == "Documents" and self.package_dir is None

    def update_list_actions(self) -> None:
        """Enable each button where its rule says it works, and grey the rest.

        If none works here, hide the row instead: ``display: none`` takes it out
        of the layout, so it leaves no empty gutter above the list (#397).
        """
        any_available = False
        for button, available in self.list_action_buttons:
            button.enabled = available()
            any_available = any_available or button.enabled
        if self.list_actions_row is not None:
            self.list_actions_row.style.display = "pack" if any_available else "none"

    @guarded
    def reload_menu(
        self, widget: toga.DetailedList | toga.Selection, **kwargs: Any
    ) -> None:
        """Rebuild the list, then fit the buttons to where it now is.

        Every change of place (opening a category, folder or package, going
        up, or a refresh) comes through here.
        """
        super().reload_menu(widget, **kwargs)
        self.update_list_actions()
        self.remember()

    @guarded
    async def handle_new(
        self, widget: toga.Widget | None = None, **kwargs: Any
    ) -> None:
        """Start a new script, project or folder where you are (#146, #398)."""
        if not self.can_add_here():
            await self.info(
                "Open Documents (or a folder in it) first: new scripts, "
                "projects and folders can't go in the bundled examples, the "
                "top, or inside a project.",
                "New",
            )
            return
        self.new_name = toga.TextInput(placeholder="Name, such as My Tool", flex=1)
        self.push_screen(
            "New",
            toga.Column(
                margin=8,
                children=[
                    *self.back_row(self.cancel_new, "Cancel"),
                    toga.Label("Name"),
                    toga.Box(children=[self.new_name]),
                    toga.Label(
                        "A script is one file, the quickest start.\n"
                        "A project is a Briefcase app: it also builds\n"
                        "on a computer for iOS, Android and desktop.\n"
                        "A folder holds them, to keep things tidy."
                    ),
                    toga.Row(
                        children=[
                            toga.Button(
                                "Script", on_press=self.create_new_script, flex=1
                            ),
                            toga.Button(
                                "Project", on_press=self.create_new_project, flex=1
                            ),
                            toga.Button(
                                "Folder", on_press=self.create_new_folder, flex=1
                            ),
                        ]
                    ),
                    toga.Row(
                        margin=(8, 0, 0, 0),
                        children=[
                            toga.Button(
                                "From AI", on_press=self.handle_new_from_ai, flex=1
                            ),
                            toga.Button(
                                "From Internet",
                                on_press=self.handle_new_from_internet,
                                flex=1,
                            ),
                        ],
                    ),
                ],
            ),
            on_back=self.cancel_new,
        )

    @guarded
    async def handle_new_from_ai(
        self, widget: toga.Widget | None = None, **kwargs: Any
    ) -> None:
        """Ask what the thing should do, then copy a prompt for an agent (#364).

        What it should do is optional: without it, the agent asks. The skill
        chosen (#383) is what the prompt follows, linked or, for an assistant
        that can't read the web, included; Share gives its file instead, to an
        assistant that takes files.
        """
        self.ai_request = toga.MultilineTextInput(
            placeholder="For example: a tip calculator with a slider", flex=1
        )
        self.ai_skill_choice = toga.Selection(
            items=[skill.label for skill in skills_folder.SKILLS], flex=1
        )
        self.ai_include_skill = toga.Switch(
            "Put the skill in the prompt",
            enabled=any(ai_prompt.bundled_skill(s) for s in skills_folder.SKILLS),
        )
        self.push_screen(
            "New from AI",
            toga.Column(
                margin=8,
                children=[
                    *self.back_row(self.cancel_new),
                    toga.Label("What should it do? (optional)"),
                    # In a row, as the Name field is, so it fills the width too
                    toga.Row(flex=1, children=[self.ai_request]),
                    toga.Label("Skill to follow"),
                    toga.Row(children=[self.ai_skill_choice]),
                    self.ai_include_skill,
                    toga.Label(
                        "Turn it on for an AI that can't read the web.\n"
                        "Copy the prompt, or share the skill as a file,\n"
                        "give it to an AI assistant, and paste its reply\n"
                        "with Paste."
                    ),
                    toga.Row(
                        margin=(8, 0),
                        children=[
                            toga.Button(
                                "Copy prompt", on_press=self.copy_ai_prompt, flex=1
                            ),
                            toga.Button(
                                "Share skill", on_press=self.share_ai_skill, flex=1
                            ),
                        ],
                    ),
                ],
            ),
            on_back=self.cancel_new,
        )

    @guarded
    def handle_new_from_internet(
        self, widget: toga.Widget | None = None, **kwargs: Any
    ) -> None:
        """Add a project or script from a URL (see :mod:`ui_internet`)."""
        self.open_internet(
            name=str(self.new_name.value) if self.new_name is not None else ""
        )

    def close_new_screens(self) -> None:
        """Close From Internet, and the New screen it was opened from."""
        super().close_new_screens()
        if self.new_name is not None:
            self.new_name = None
            self.pop_screen()

    def chosen_skill(self) -> skills_folder.Skill:
        """The skill the From AI screen's Selection shows."""
        choice = getattr(self, "ai_skill_choice", None)
        return skills_folder.by_label(str(choice.value) if choice else "")

    @guarded
    async def copy_ai_prompt(
        self, widget: toga.Widget | None = None, **kwargs: Any
    ) -> None:
        """Copy the prompt for what was typed, so an agent can make it."""
        request = str(self.ai_request.value) if self.ai_request is not None else ""
        skill = self.chosen_skill()
        text = None
        if self.ai_include_skill is not None and self.ai_include_skill.value:
            text = ai_prompt.bundled_skill(skill)
            if text is None:
                await self.info("That skill isn't in this build.", "New from AI")
                return
        if not clipboard.write_text(ai_prompt.build_prompt(request, text, skill)):
            await self.error("Couldn't copy the prompt.", "New from AI")
            return
        await self.info(
            "Copied. Give it to an AI assistant, then paste its reply with Paste.",
            "New from AI",
        )

    @guarded
    async def share_ai_skill(
        self, widget: toga.Widget | None = None, **kwargs: Any
    ) -> None:
        """Share the chosen skill's file from the Skills folder (#383)."""
        skill = self.chosen_skill()
        data = Path(self.data_path)
        skills_folder.refresh(data, sys.platform)  # as it is in this build
        path = skills_folder.skill_file(data, skill)
        if path is None:
            await self.info("That skill isn't in this build.", "Share skill")
            return
        if not open_share_sheet(widget or self.ai_skill_choice, path):
            await self.info("This device has nowhere to share it.", "Share skill")

    @guarded
    def cancel_new(self, widget: toga.Widget | None = None, **kwargs: Any) -> None:
        """Back, creating nothing."""
        self.new_name = None
        self.new_details = {}
        self.pop_screen()

    @guarded
    async def create_new_folder(
        self, widget: toga.Widget | None = None, **kwargs: Any
    ) -> None:
        """Make a folder with the typed name, then back to the list (#398).

        A name that can't be used says why and keeps the New screen, with the
        typing, so it can be fixed.
        """
        typed = str(self.new_name.value) if self.new_name is not None else ""
        name = folders.clean_foldername(typed)
        if problem := folders.folder_name_problem(name):
            await self.info(problem, "New Folder")
            return
        try:
            folders.make_folder(self.get_current_dir(), name)
        except FileExistsError:
            await self.info(f"{name} already exists here.", "New Folder")
            return
        except OSError as error:
            await self.error(f"Couldn't make the folder: {error}", "New Folder")
            return
        self.new_name = None
        self.pop_screen()  # the name
        self.reload_menu(self.script_list)

    @guarded
    async def create_new_script(
        self, widget: toga.Widget | None = None, **kwargs: Any
    ) -> None:
        """Ask for the script's details, then make it from the template."""
        await self.ask_new_details("Script", [("description", "Description")])

    @guarded
    async def create_new_project(
        self, widget: toga.Widget | None = None, **kwargs: Any
    ) -> None:
        """Ask for the project's details, then make it from the template."""
        await self.ask_new_details(
            "Project",
            [
                ("description", "Description"),
                ("bundle", "Bundle, such as com.example"),
                ("author", "Author"),
            ],
        )

    async def ask_new_details(self, kind: str, fields: list[tuple[str, str]]) -> None:
        """The details screen: everything but the name is optional."""
        typed = str(self.new_name.value) if self.new_name is not None else ""
        try:
            new_items.module_name(typed)
        except new_items.NameProblem as problem:
            await self.info(str(problem), "New")
            return
        self.new_details = {
            key: toga.TextInput(placeholder=label, flex=1) for key, label in fields
        }
        make = self.make_new_script if kind == "Script" else self.make_new_project
        rows: list[toga.Widget] = []
        for (key, label), field in zip(fields, self.new_details.values(), strict=True):
            rows += [toga.Label(label.split(",")[0]), toga.Box(children=[field])]
        self.push_screen(
            f"New {kind}",
            toga.Column(
                margin=8,
                children=[
                    *self.back_row(self.back_new),
                    toga.Label(f"{new_items.title_of(typed)}: optional details"),
                    *rows,
                    toga.Label(
                        # Lines short enough for an iPhone SE in portrait
                        "Dependencies go in the file itself:\n"
                        "it has TODO comments saying where\n"
                        "(MyPyStub has no editor)."
                    ),
                    toga.Button(f"Create {kind}", on_press=make),
                ],
            ),
            on_back=self.back_new,
        )

    @guarded
    def back_new(self, widget: toga.Widget | None = None, **kwargs: Any) -> None:
        """Back to the name, keeping what was typed there."""
        self.new_details = {}
        self.pop_screen()

    def detail(self, key: str) -> str:
        """What was typed in the details screen's `key` field, or ""."""
        field = self.new_details.get(key)
        return str(field.value) if field is not None else ""

    @guarded
    async def make_new_script(
        self, widget: toga.Widget | None = None, **kwargs: Any
    ) -> None:
        """Make the script, then show its Info."""
        await self.create_new(
            lambda folder, typed: new_items.create_script(
                folder, typed, self.detail("description")
            )
        )

    @guarded
    async def make_new_project(
        self, widget: toga.Widget | None = None, **kwargs: Any
    ) -> None:
        """Make the project, then show its Info."""
        await self.create_new(
            lambda folder, typed: new_items.create_project(
                folder,
                typed,
                self.detail("description"),
                self.detail("bundle"),
                self.detail("author"),
            )
        )

    async def create_new(self, make: Callable[[Path, str], Path]) -> None:
        """Make the new item with `make`, back to the list, and open its Info."""
        typed = str(self.new_name.value) if self.new_name is not None else ""
        try:
            made = make(self.get_current_dir(), typed)
        except new_items.NameProblem as problem:
            await self.info(str(problem), "New")
            return
        except new_items.TemplateProblem as problem:
            await self.error(str(problem), "Damaged template")
            return
        except OSError as error:
            await self.error(f"Couldn't create it: {error}", "New")
            return
        # Not whatever was followed here before, if that was deleted in Files
        if (old := self.followed(made)) is not None and old.path == made.resolve():
            self.origin_store().forget(old.key)
        self.new_name = None
        self.new_details = {}
        self.pop_screen()  # the details
        self.pop_screen()  # the name
        self.reload_menu(self.script_list)
        await self.show_info_for(made)
