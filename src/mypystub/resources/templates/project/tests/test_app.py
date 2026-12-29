"""App Template's tests: ``uv run pytest`` or ``briefcase dev --test`` runs them.

Add tests of your own app's logic here.
"""

from app_template import app  # pyright: ignore


def test_the_app_has_a_main() -> None:
    """The bootstrap (and MyPyStub) start the app by calling its main()."""
    assert callable(app.main)
