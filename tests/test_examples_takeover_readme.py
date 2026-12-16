"""The takeover README lists every widget the launcher registers with Toga."""

import re
from pathlib import Path

import togax_jkingok

import mypystub

README = Path(mypystub.__file__).parent / "resources/examples/takeover/README.md"
REGISTERED = re.compile(r'^\s*@toga\.register_impl\("(\w+)"\)', re.MULTILINE)


def registered() -> set[tuple[str, str]]:
    """(widget, file) for each @toga.register_impl in the launcher's code."""
    found = set()
    for package in (mypystub, togax_jkingok):
        root = Path(package.__file__).parent
        for path in root.glob("*.py"):
            for name in REGISTERED.findall(path.read_text(encoding="utf-8")):
                found.add((name, f"{root.name}/{path.name}"))
    return found


def test_every_registration_is_in_the_readme() -> None:
    rows = [
        line
        for line in README.read_text(encoding="utf-8").splitlines()
        if line.startswith("| `")
    ]
    assert registered(), "the pattern no longer finds any registrations"
    for name, path in registered():
        assert any(f"`{name}`" in row and path in row for row in rows), (
            f"{path} registers {name}: add it to the takeover README's table"
        )
