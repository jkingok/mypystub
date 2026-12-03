"""The prompt the New screen's "From AI" option copies for an agent (#364).

The agent follows a MyPyStub skill, chosen on the screen (#383), so the prompt
stays short and the skill is the one place the rules live. By default the
prompt links to the skill in the public repository. An assistant that can't
read the web gets the app's own copy of the skill in the prompt instead
(:func:`bundled_skill`). Free of Toga imports, so it can be unit tested on
desktop.
"""

from __future__ import annotations

from .skills_folder import SCRIPT, Skill, bundled_text

# The script skill on the public repository's main branch
SKILL_URL = SCRIPT.url
INSTRUCTIONS = SCRIPT.instructions


def bundled_skill(skill: Skill = SCRIPT) -> str | None:
    """The app's own copy of `skill`, or None if it isn't usable."""
    return bundled_text(skill)


def build_prompt(
    request: str = "", text: str | None = None, skill: Skill = SCRIPT
) -> str:
    """The text to give an agent: follow `skill`, for what the person wants.

    `request` may be empty: the agent then asks what to make. `text` is the
    skill's text to include, for an assistant that can't read the web; without
    it the prompt links to the skill.
    """
    wanted = " ".join(request.split())
    if text:
        start = f"Follow the {skill.title} below exactly. "
    else:
        start = f"Read {skill.url} and follow it exactly. "
    if wanted:
        end = f"What it should do: {wanted}"
    else:
        end = "First ask me what it should do."
    prompt = f"{start}{skill.instructions}\n\n{end}"
    if text:
        prompt += f"\n\nThe skill:\n\n<skill>\n{text}\n</skill>"
    return prompt
