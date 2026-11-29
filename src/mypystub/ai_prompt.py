"""The prompt the New screen's "From AI" option copies for an agent (#364).

The agent follows the MyPyStub script skill, so the prompt stays short and the
skill is the one place the rules live. By default the prompt links to the skill
in the public repository. An assistant that can't read the web gets the app's
own copy of the skill in the prompt instead (:func:`bundled_skill`). Free of
Toga imports, so it can be unit tested on desktop.
"""

from __future__ import annotations

import re
from importlib import resources

# The skill for a script or a web page, on the public repository's main branch
SKILL_URL = (
    "https://raw.githubusercontent.com/jkingok/mypystub/refs/heads/main/"
    "skills/mypystub-script/SKILL.md"
)

# A checkout without symbolic links leaves a one-line path in place of the
# bundled copy (see template_links); that isn't the skill
LINK_STUB = re.compile(r"(\.\./)+[\w.\-/]+")

INSTRUCTIONS = (
    "Make it for MyPyStub on an iPhone or Android. "
    "If it is a web page with no Python behind it, give the HTML alone, in one "
    "code block, ready to paste. Give nothing else but that block and one "
    "sentence."
)


def bundled_skill() -> str | None:
    """The app's own copy of the script skill, or None if it isn't usable."""
    skill = resources.files("mypystub") / "resources" / "skills" / "mypystub-script"
    try:
        text = (skill / "SKILL.md").read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if not text or LINK_STUB.fullmatch(text):
        return None
    return text


def build_prompt(request: str = "", skill: str | None = None) -> str:
    """The text to give an agent: follow the skill, for what the person wants.

    `request` may be empty: the agent then asks what to make. `skill` is the
    skill's text to include, for an assistant that can't read the web; without
    it the prompt links to the skill.
    """
    wanted = " ".join(request.split())
    if skill:
        start = "Follow the MyPyStub script skill below exactly. "
    else:
        start = f"Read {SKILL_URL} and follow it exactly. "
    if wanted:
        end = f"What it should do: {wanted}"
    else:
        end = "First ask me what it should do."
    text = f"{start}{INSTRUCTIONS}\n\n{end}"
    if skill:
        text += f"\n\nThe skill:\n\n<skill>\n{skill}\n</skill>"
    return text
