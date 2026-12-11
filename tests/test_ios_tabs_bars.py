"""SafeArea tabs fill the window, under Toga's opaque tab bar (iPad).

UIKit keeps a tab's view clear of an opaque tab bar, and on iPad it also took
the bar's height off the bottom, leaving a gap. A SafeArea pads for the bars
itself, so its tab's view may go under them; other content keeps Toga's layout.
"""

from __future__ import annotations

import types
from types import SimpleNamespace

import toga

from mypystub import ios_tabs
from tests import support_ui  # noqa: F401 (selects the dummy backend)
from tests.support_impls import Factory, factory_fixture  # noqa: F401 (fixture)
from tests.support_ios_tabs import toga_ios_fixture  # noqa: F401 (fixture)
from togax_jkingok import SafeArea, SafeColumn


def impl_of(widget: toga.Widget) -> SimpleNamespace:
    """A tab content's impl, as Toga's OptionContainer is given it."""
    return SimpleNamespace(interface=widget, refresh=lambda: None)


def test_a_safe_area_tab_goes_under_the_bars(
    toga_ios: types.ModuleType, factory: Factory
) -> None:
    assert ios_tabs.register()
    impl = factory.registered["OptionContainer"]()
    # Not built: with the platform made iOS, building one would reach for UIKit
    impl.add_option(0, "List", impl_of(SafeArea.__new__(SafeArea)), None)
    (tab,) = impl.sub_containers
    assert tab.controller.extendedLayoutIncludesOpaqueBars is True


def test_other_content_keeps_toga_layout(
    toga_ios: types.ModuleType, factory: Factory
) -> None:
    """A script's own tabs may not keep clear of the bars, so they stay clear."""
    assert ios_tabs.register()
    impl = factory.registered["OptionContainer"]()
    impl.add_option(0, "Plain", impl_of(toga.Box()), None)
    impl.add_option(1, "None", None, None)
    assert [
        tab.controller.extendedLayoutIncludesOpaqueBars for tab in impl.sub_containers
    ] == [False, False]


def test_keeps_clear_itself_only_for_a_safe_area() -> None:
    assert ios_tabs.keeps_clear_itself(impl_of(SafeColumn()))
    assert not ios_tabs.keeps_clear_itself(impl_of(toga.Box()))
    assert not ios_tabs.keeps_clear_itself(None)
