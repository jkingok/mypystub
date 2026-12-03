"""Web pages can be fixed to the app's appearance (Android's WebView ignores it).

Android's WebView can keep ``prefers-color-scheme`` light while a Material 3
DayNight app is dark, so there the launcher's pages are given the app's dark
mode instead of asking the web view.
"""

import pytest

pytest.importorskip("toga_dummy")

from mypystub import pages, ui

LIGHT_CODE = pages.code_css(False)
DARK_CODE = pages.code_css(True)
MEDIA = "@media (prefers-color-scheme: dark)"


def test_by_default_a_page_follows_the_web_view() -> None:
    page = pages.html_page("<p>hi</p>")
    assert 'content="light dark"' in page
    assert "color-scheme: light dark;" in page
    assert LIGHT_CODE in page and DARK_CODE in page
    assert MEDIA in page
    assert "${" not in page


def test_a_dark_page_has_only_dark_colours() -> None:
    page = pages.html_page("<p>hi</p>", dark_mode=True)
    assert 'content="dark"' in page
    assert "color-scheme: dark;" in page
    assert DARK_CODE in page and LIGHT_CODE not in page
    assert MEDIA not in page


def test_a_light_page_has_only_light_colours() -> None:
    page = pages.html_page("<p>hi</p>", dark_mode=False)
    assert 'content="light"' in page
    assert "color-scheme: light;" in page
    assert LIGHT_CODE in page and DARK_CODE not in page
    assert MEDIA not in page


def test_the_page_leaves_its_colours_to_the_browser() -> None:
    """No palette: only code blocks set colours, in forms old web views read.

    ``light-dark()`` needs Chrome 123, and older Android WebViews dropped the
    colours that used it.
    """
    page = pages.html_page("<p>hi</p>")
    assert "light-dark(" not in page and "var(--" not in page
    body = page[page.index("body {") : page.index("}", page.index("body {"))]
    assert "color" not in body


@pytest.mark.parametrize("dark", [True, False])
def test_android_pages_take_the_apps_dark_mode(
    proto: ui.Prototype, monkeypatch: pytest.MonkeyPatch, dark: bool
) -> None:
    monkeypatch.setattr(ui.sys, "platform", "android")
    monkeypatch.setattr(type(proto.app), "dark_mode", property(lambda _: dark))
    assert proto.page_dark_mode() is dark


@pytest.mark.parametrize("platform", ["ios", "darwin", "linux", "win32"])
def test_elsewhere_pages_follow_the_web_view(
    proto: ui.Prototype, monkeypatch: pytest.MonkeyPatch, platform: str
) -> None:
    monkeypatch.setattr(ui.sys, "platform", platform)
    assert proto.page_dark_mode() is None
