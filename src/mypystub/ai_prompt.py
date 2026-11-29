"""The prompt the New screen's "From AI" option copies for an agent (#364).

The agent reads the skill from the public repository and follows it, so the
prompt stays short and the skill is the one place the rules live. Free of Toga
imports, so it can be unit tested on desktop.
"""

from __future__ import annotations

# The skill for a script or a web page, on the public repository's main branch
SKILL_URL = (
    "https://raw.githubusercontent.com/jkingok/mypystub/refs/heads/main/"
    "skills/mypystub-script/SKILL.md"
)


def build_prompt(request: str) -> str:
    """The text to give an agent: follow the skill, for what the person wants."""
    wanted = " ".join(request.split())
    return (
        f"Read {SKILL_URL} and follow it exactly. "
        "Make what is described below for MyPyStub on an iPhone or Android. "
        "If it is a web page with no Python behind it, give the HTML alone, in one "
        "code block, ready to paste. Give nothing else but that block and one "
        "sentence.\n\n"
        f"What it should do: {wanted}"
    )
