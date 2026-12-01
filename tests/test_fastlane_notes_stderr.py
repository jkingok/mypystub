"""fastlane/Fastfile: output the lanes read must not include stderr.

fastlane's sh returns stdout and stderr together unless separate_stderr: true.
uv writes its "Installed N packages" lines to stderr, so a lane that reads a
command's output would otherwise pick them up (they reached TestFlight's notes).
"""

from pathlib import Path

FASTFILE = Path(__file__).parent.parent / "fastlane" / "Fastfile"

# Every sh(...) call whose result a lane reads. Each one is named by a fragment of
# its command, so a new capture elsewhere should be added here too.
CAPTURES = [
    "collect_changes.py --release-notes",
    "collect_changes.py --notes",
    "set_version.py #{date_version} #{build_number}",
    "git -C .. rev-parse --abbrev-ref HEAD",
    "git -C .. tag --merged origin/main",
    "git -C .. tag --list '#{date_version}",
]


def call_text(source: str, fragment: str) -> str:
    """The code line that runs sh(...) with fragment in it (not a comment)."""
    for line in source.splitlines():
        if fragment in line and "sh(" in line and not line.lstrip().startswith("#"):
            return line
    raise AssertionError(f"no sh(...) call contains {fragment!r}")


def test_capturing_calls_drop_stderr() -> None:
    source = FASTFILE.read_text()
    for fragment in CAPTURES:
        assert "separate_stderr: true" in call_text(source, fragment), fragment
