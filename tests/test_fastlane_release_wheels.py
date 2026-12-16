"""fastlane/Fastfile: GitHub Releases carry the wheelhouse's wheels.

People who turn a script into their own Briefcase app need the wheels MyPyStub
was built with, so every Release attaches every .whl in the folder that
pyproject.toml points pip at, whatever wheels are there.
"""

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).parent.parent
FASTFILE = ROOT / "fastlane" / "Fastfile"


def function_body(source: str, name: str) -> str:
    """The Ruby source of `def name` up to its closing `end`."""
    match = re.search(rf"^def {name}\b.*?^end$", source, re.MULTILINE | re.DOTALL)
    assert match, f"no def {name} in the Fastfile"
    return match.group(0)


def test_release_attaches_wheelhouse_wheels() -> None:
    body = function_body(FASTFILE.read_text(), "publish_release")
    assert "upload_assets: assets + wheelhouse_wheels" in body


def test_wheelhouse_is_globbed_not_listed() -> None:
    body = function_body(FASTFILE.read_text(), "wheelhouse_wheels")
    assert 'Dir.glob(File.join(folder, "*.whl"))' in body


def test_wheelhouse_matches_briefcase_find_links() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    args = pyproject["tool"]["briefcase"]["app"]["mypystub"][
        "requirement_installer_args"
    ]
    folder = args[args.index("--find-links") + 1]
    assert Path(folder) == Path("wheelhouse")
    body = function_body(FASTFILE.read_text(), "wheelhouse_wheels")
    assert 'File.join("..", "wheelhouse")' in body
