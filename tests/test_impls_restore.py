"""A script's toga.register_impl lasts for its run only.

These use Toga's real factory (the dummy backend), so a change in how Toga
keeps registrations fails here rather than in the launcher.
"""

from __future__ import annotations

import warnings
from collections.abc import Iterator
from pathlib import Path

import pytest
import toga
from toga.platform import get_factory

from mypystub import runner
from mypystub.impls import Registrations
from tests import support_ui  # noqa: F401 (selects the dummy backend)


@pytest.fixture
def factory() -> Iterator[object]:
    """Toga's factory, put back after the test whatever it did."""
    made = get_factory()
    snapshot = Registrations()
    yield made
    snapshot.restore()


def register(name: str, cls: type) -> type:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # replacing is the point
        return toga.register_impl(name)(cls)


def test_toga_keeps_registrations_as_expected(factory: object) -> None:
    """What Registrations relies on: _overrides and the attribute per name."""

    class Mine:
        pass

    register("Divider", Mine)
    assert factory._overrides["Divider"] is Mine  # type: ignore[attr-defined]
    assert vars(factory)["Divider"] is Mine


def test_a_new_registration_is_undone(factory: object) -> None:
    original = factory.Divider  # type: ignore[attr-defined]  (loads Toga's)
    snapshot = Registrations()

    class Mine(original):  # type: ignore[misc, valid-type]
        pass

    register("Divider", Mine)
    assert factory.Divider is Mine  # type: ignore[attr-defined]
    snapshot.restore()
    assert factory.Divider is original  # type: ignore[attr-defined]
    assert "Divider" not in factory._overrides  # type: ignore[attr-defined]


def test_the_launchers_registration_comes_back(factory: object) -> None:
    class Launchers:
        pass

    class Scripts:
        pass

    register("Divider", Launchers)
    snapshot = Registrations()
    register("Divider", Scripts)
    snapshot.restore()
    assert factory.Divider is Launchers  # type: ignore[attr-defined]
    assert factory._overrides["Divider"] is Launchers  # type: ignore[attr-defined]


def test_a_name_never_loaded_loads_again(factory: object) -> None:
    vars(factory).pop("Switch", None)
    snapshot = Registrations()

    class Mine:
        pass

    register("Switch", Mine)
    snapshot.restore()
    assert "Switch" not in vars(factory)
    assert factory.Switch is not Mine  # type: ignore[attr-defined]  (from Toga)


def test_a_run_undoes_its_registrations(factory: object, tmp_path: Path) -> None:
    script = tmp_path / "registers.py"
    script.write_text(
        "import warnings\n"
        "import toga\n"
        "warnings.simplefilter('ignore', RuntimeWarning)\n"
        "@toga.register_impl('Divider')\n"
        "class Mine:\n"
        "    pass\n"
    )
    original = factory.Divider  # type: ignore[attr-defined]
    context = runner.RunContext(runner.target_for(script, tmp_path)).open()
    try:
        context.run()
        assert factory.Divider.__name__ == "Mine"  # type: ignore[attr-defined]
    finally:
        context.close()
    assert factory.Divider is original  # type: ignore[attr-defined]
