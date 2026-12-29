"""Run the tests in ``briefcase dev --test`` and ``briefcase run ... --test``.

Briefcase runs this module, named for the app, and reads the EXIT line it ends
with. Put your tests in ``test_*.py`` files beside it. On a computer,
``uv run pytest`` runs them too, without Briefcase.
"""

import os
import tempfile
from pathlib import Path

import pytest


def run_tests() -> None:
    """Run pytest over this folder, then print the line Briefcase looks for."""
    os.chdir(Path(__file__).parent.parent)
    code = pytest.main(
        [
            "-vv",
            "--color=no",
            # A phone's app folder can't be written, so keep the cache elsewhere
            "-o",
            f"cache_dir={Path(tempfile.gettempdir()) / '.pytest_cache'}",
            "tests",
        ]
    )
    print(f">>>>>>>>>> EXIT {int(code)} <<<<<<<<<<")


if __name__ == "__main__":
    run_tests()
