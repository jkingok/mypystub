"""Which bundled examples the strict example checks skip.

Contributed code vendored from another project is kept as its author wrote it,
so it is easy to update from upstream. ruff and pyright skip it too
(``pyproject.toml``, ``.pre-commit-config.yaml``).
"""

from pathlib import Path

EXAMPLES = Path(__file__).parent.parent / "src" / "mypystub" / "resources" / "examples"

# t-arn's FileBrowser, with his taTogaLib library
VENDORED = (EXAMPLES / "contrib" / "t-arn",)


def is_vendored(path: Path) -> bool:
    """Whether `path` is in vendored contributed code."""
    return any(path.is_relative_to(folder) for folder in VENDORED)
