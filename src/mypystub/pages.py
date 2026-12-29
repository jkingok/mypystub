"""Render Markdown and wrap HTML for the in-app web views (Help and About).

Kept free of Toga imports so it can be unit tested on desktop. The page's HTML
and CSS live in ``resources/templates/page.html``.
"""

import html
import re
from functools import cache
from pathlib import Path
from string import Template
from typing import Any
from urllib.parse import urlsplit
from xml.etree.ElementTree import Element

from markdown import Markdown
from markdown import markdown as md
from markdown.extensions import Extension
from markdown.extensions.tables import TableExtension
from markdown.preprocessors import Preprocessor
from markdown.treeprocessors import Treeprocessor

TEMPLATES = Path(__file__).parent / "resources" / "templates"

# Pygments styles for code blocks, chosen for contrast on the browser's light
# and dark backgrounds
LIGHT_STYLE = "default"
DARK_STYLE = "github-dark"


# Link schemes a README may use; anything else (javascript:, data:, file:...)
# has its link removed. An empty scheme is a relative link or #anchor.
SAFE_SCHEMES = frozenset({"", "http", "https", "mailto"})


def _is_table_start(header: str, delimiter: str) -> bool:
    """Whether two lines are a table's header and its ``|:---|---:|`` row.

    Four or more spaces before the header make it an indented code block.
    """
    return (
        "|" in header
        and not header.startswith("    ")
        and "|" in delimiter
        and "-" in delimiter
        and set(delimiter) <= set("|:- ")
    )


class _TablesAfterText(Preprocessor):
    """Let a table start right under a line of text, as GitHub does.

    Python-Markdown wants a blank line before a table, so this adds it. It runs
    after fenced code has been set aside, so code blocks aren't touched.
    """

    def run(self, lines: list[str]) -> list[str]:
        """Add a blank line before each table header that follows text."""
        result: list[str] = []
        for index, line in enumerate(lines):
            following = lines[index + 1] if index + 1 < len(lines) else ""
            if result and result[-1].strip() and _is_table_start(line, following):
                result.append("")
            result.append(line)
        return result


class _ScrollingTables(Treeprocessor):
    """Put each table in a ``div.table-scroll``, so wide ones scroll by themselves."""

    def run(self, root: Element) -> None:
        """Wrap every table in place."""
        for parent in list(root.iter()):
            for index, child in enumerate(list(parent)):
                if child.tag == "table":
                    box = Element("div", {"class": "table-scroll"})
                    box.tail, child.tail = child.tail, None
                    box.append(child)
                    parent[index] = box


class _Tables(TableExtension):
    """Python-Markdown's tables, closer to GitHub's and made to fit a phone."""

    def extendMarkdown(self, md: Markdown) -> None:
        """Add the table parser and the two adjustments above."""
        super().extendMarkdown(md)
        # Below fenced_code's 25, so it sees placeholders instead of code
        md.preprocessors.register(_TablesAfterText(md), "tables_after_text", 10)
        md.treeprocessors.register(_ScrollingTables(md), "scrolling_tables", 5)


def _markdown_options() -> dict[str, Any]:
    """Extensions for tables and fenced code, highlighted if Pygments is there."""
    try:
        import pygments  # noqa: F401
    except ImportError:
        return {"extensions": ["fenced_code", _Tables()]}
    return {
        "extensions": ["fenced_code", "codehilite", _Tables()],
        "extension_configs": {
            "codehilite": {"guess_lang": False, "css_class": "codehilite"}
        },
    }


def help_html(markdown_text: str) -> str:
    """Render Help page Markdown, highlighting ```python code with Pygments.

    Unlabelled code blocks are left plain. Without Pygments, code blocks still
    render, just uncoloured.
    """
    return md(markdown_text, **_markdown_options())


def safe_url(url: str) -> bool:
    """Whether a link or image URL from untrusted Markdown may be kept."""
    # Browsers ignore control characters and spaces inside a scheme, so
    # "java\tscript:" must be read as "javascript:"
    cleaned = "".join(ch for ch in url if ch > " ")
    try:
        scheme = urlsplit(cleaned).scheme.lower()
    except ValueError:
        return False
    return scheme in SAFE_SCHEMES


class _SafeLinks(Treeprocessor):
    """Drop link targets and image sources that could run code."""

    def run(self, root: Element) -> None:
        """Remove unsafe ``href`` and ``src`` attributes in place."""
        for element in root.iter():
            for attribute in ("href", "src"):
                value = element.get(attribute)
                if value is not None and not safe_url(value):
                    del element.attrib[attribute]


class _UntrustedMarkdown(Extension):
    """Treat raw HTML as text, and keep only safe links."""

    def extendMarkdown(self, md: Markdown) -> None:
        """Turn off raw HTML blocks and inline tags; add the link filter."""
        md.preprocessors.deregister("html_block")
        md.inlinePatterns.deregister("html")
        md.treeprocessors.register(_SafeLinks(md), "safe_links", 0)


def prose_html(text: str) -> str:
    """Plain text as a ``pre.prose`` block: line breaks kept, long lines wrapped."""
    return f'<pre class="prose">{html.escape(text)}</pre>'


def readme_html(text: str, name: str) -> str:
    """Render a README that came from the user or a download, not the app.

    Markdown READMEs are rendered like the Help page, but raw HTML is shown
    as text and links that could run code are removed. Other READMEs (such
    as ``README.txt``) keep their line breaks but wrap to the width, since
    their paragraphs are often single long lines.
    """
    if not name.lower().endswith((".md", ".markdown")):
        return prose_html(text)
    options = _markdown_options()
    options["extensions"] = [*options["extensions"], _UntrustedMarkdown()]
    return md(text, **options)


def _for_appearance(light: str, dark: str, dark_mode: bool | None) -> str:
    """`light` or `dark` CSS, or both with `dark` under a dark-scheme media query.

    Plain rules and a media query, which every web view understands; an older
    one without the query keeps the light colours.

    `dark_mode` None leaves the choice to the web view's ``prefers-color-scheme``.
    True or False fixes it, for web views that don't follow the app (Android's,
    whose media query can stay light while the app is dark).
    """
    if dark_mode is None:
        return f"{light}\n@media (prefers-color-scheme: dark) {{\n{dark}\n}}"
    return dark if dark_mode else light


def color_scheme(dark_mode: bool | None) -> str:
    """The page's ``color-scheme``: both appearances, or the one fixed."""
    if dark_mode is None:
        return "light dark"
    return "dark" if dark_mode else "light"


@cache
def code_css(dark_mode: bool | None = None) -> str:
    """Pygments CSS for `.codehilite` blocks in an appearance (`_for_appearance`).

    Pygments' own block background is dropped, so code keeps the page's card
    colour (see ``pre`` in page.html). Empty if Pygments isn't available.
    """
    try:
        from pygments.formatters import HtmlFormatter
    except ImportError:
        return ""
    reset = ".codehilite { background: none; }"
    light = HtmlFormatter(style=LIGHT_STYLE).get_style_defs(".codehilite")
    dark = HtmlFormatter(style=DARK_STYLE).get_style_defs(".codehilite")
    return _for_appearance(f"{light}\n{reset}", f"{dark}\n{reset}", dark_mode)


@cache
def _page_template() -> Template:
    """The page template, read once."""
    return Template((TEMPLATES / "page.html").read_text(encoding="utf-8"))


def html_page(body: str, dark_mode: bool | None = None) -> str:
    """Wrap an HTML fragment in the page template used by the in-app web views.

    `dark_mode` fixes the page's appearance; None follows the web view's own
    ``prefers-color-scheme`` (see `_for_appearance`).
    """
    return _page_template().substitute(
        body=body,
        color_scheme=color_scheme(dark_mode),
        code_css=code_css(dark_mode),
    )


# A heading at the very start of a page, and what it says
_LEADING_HEADING = re.compile(r"\s*<h([1-3])>(.*?)</h\1>\s*", re.DOTALL)


def without_title(body: str, title: str) -> str:
    """`body` without its opening heading, if that only repeats `title`.

    A page shown on its own screen already has the title in the window's
    title bar, so the same words again at the top of the page are noise.
    """
    match = _LEADING_HEADING.match(body)
    if match and html.unescape(match.group(2)).strip() == title.strip():
        return body[match.end() :]
    return body
