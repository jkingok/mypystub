"""The skills as files, in a Skills folder the List doesn't show (#383).

Chatbots that take files can be given a skill directly: the From AI screen
shares one through the share sheet, and the Files app shows the folder too
(on iOS it is in Documents; on Android the documents provider serves it).

The folder is in the data folder, kept up to date at each start. Each skill
is in a folder of its own named for it, as ``SKILL.md``, the layout Agent
Skills are installed from (``Skills/mypystub-script/SKILL.md``):

- **iOS and Android:** copies. Files can't follow a link into the app bundle
  (iOS), and on Android the bundled files are inside the APK.
- **Desktop:** links to the bundled files, so a checkout's edits show at once;
  a copy where a link can't be made (Windows without the right).

A file named :data:`MARKER` in a folder hides that folder from the List and
from folder counts, wherever it is (see scan).

Kept free of Toga imports, so it can be unit tested on desktop.
"""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path

log = logging.getLogger(__name__)

FOLDER = "Skills"
# A folder holding this file isn't shown in the List (a dotfile: hidden in
# the List and in Files too)
MARKER = ".hidden-from-list"
# A checkout without symbolic links leaves a one-line path instead (see
# template_links); that isn't the skill
LINK_STUB = re.compile(r"(\.\./)+[\w.\-/]+")
COPY_PLATFORMS = frozenset({"ios", "android"})
# What a skill's file is called, by the Agent Skills convention
FILE = "SKILL.md"


# Where the skills are published: the public repository's main branch
PUBLIC_SKILLS = (
    "https://raw.githubusercontent.com/jkingok/mypystub/refs/heads/main/skills"
)


@dataclass(frozen=True)
class Skill:
    """One bundled skill, as From AI uses it to prompt and to share."""

    label: str  # what the Selection shows
    name: str  # its folder, under resources/skills and in the Skills folder
    title: str  # how the prompt names it
    instructions: str  # what the prompt asks for, after naming the skill

    def path_in(self, folder: Path) -> Path:
        """Its file in the Skills `folder`: ``<name>/SKILL.md``."""
        return folder / self.name / FILE

    @property
    def url(self) -> str:
        """The published skill, for an assistant that can read the web."""
        return f"{PUBLIC_SKILLS}/{self.name}/{FILE}"


SCRIPT = Skill(
    "Script or web page (mypystub-script)",
    "mypystub-script",
    "MyPyStub script skill",
    "Make it for MyPyStub on an iPhone or Android. "
    "If it is a web page with no Python behind it, give the HTML alone, in one "
    "code block, ready to paste. Give nothing else but that block and one "
    "sentence.",
)
APP = Skill(
    "Briefcase project (mypystub-app)",
    "mypystub-app",
    "MyPyStub app skill",
    "Make it as a MyPyStub project: a Briefcase app that runs inside MyPyStub "
    "on an iPhone or Android, and on its own. Start from the project that "
    "MyPyStub's New makes: give only the files you add or change, each in its "
    "own code block, headed with its path in the project, and never a whole "
    "pyproject.toml.",
)
SKILLS = (SCRIPT, APP)


def by_label(label: str) -> Skill:
    """The skill the Selection shows as `label`; the script skill if none is."""
    return next((skill for skill in SKILLS if skill.label == label), SCRIPT)


def bundled(skill: Skill) -> Traversable:
    """The app's own copy of `skill`'s SKILL.md."""
    return resources.files("mypystub") / "resources" / "skills" / skill.name / FILE


def is_hidden(folder: Path) -> bool:
    """Whether `folder` is one the List leaves out (it holds :data:`MARKER`)."""
    return (folder / MARKER).is_file()


def bundled_text(skill: Skill) -> str | None:
    """`skill`'s text as bundled, or None if this build hasn't a usable copy."""
    try:
        text = bundled(skill).read_text(encoding="utf-8")
    except OSError:
        return None
    return text.strip() if _usable(text) else None


def _usable(text: str) -> bool:
    stripped = text.strip()
    return bool(stripped) and not LINK_STUB.fullmatch(stripped)


def _link(target: Path, source: Path) -> bool:
    """Make `target` a link to `source`, unless it already is; False if it can't."""
    if target.is_symlink() and Path(os.readlink(target)) == source:
        return True
    try:
        if target.is_symlink() or target.exists():
            target.unlink()
        target.symlink_to(source)
    except OSError as error:
        log.info(f"Couldn't link {target.name}, copying instead: {error}")
        return False
    return True


def _copy(target: Path, text: str) -> None:
    """Write `text` to `target`, unless it already holds it."""
    if target.is_symlink():
        target.unlink()
    elif target.is_file() and target.read_text(encoding="utf-8") == text:
        return
    target.write_text(text, encoding="utf-8")


def refresh(data: Path, platform: str) -> Path:
    """Make ``data/Skills`` hold the bundled skills as they are now.

    Copies on iOS and Android, links elsewhere (copies if a link fails). A
    skill that isn't usable in this build is left out. Returns the folder.
    """
    folder = data / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    (folder / MARKER).touch()
    for skill in SKILLS:
        source = bundled(skill)
        target = skill.path_in(folder)
        try:
            text = source.read_text(encoding="utf-8")
        except OSError as error:
            log.warning(f"The {skill.name} skill isn't in this build: {error}")
            continue
        if not _usable(text):
            log.warning(f"The {skill.name} skill is a link checked out as text")
            continue
        target.parent.mkdir(exist_ok=True)
        if (
            platform not in COPY_PLATFORMS
            and isinstance(source, Path)
            and _link(target, source.resolve())
        ):
            continue
        _copy(target, text)
    return folder


def skill_file(data: Path, skill: Skill) -> Path | None:
    """`skill`'s file in the Skills folder, or None if it isn't there."""
    path = skill.path_in(data / FOLDER)
    return path if path.is_file() else None
