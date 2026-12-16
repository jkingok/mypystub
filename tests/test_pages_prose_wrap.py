"""Plain-text READMEs and licences wrap to the page width instead of scrolling."""

import re

from mypystub.pages import html_page, prose_html, readme_html


def test_plain_text_readme_uses_prose_block() -> None:
    """A README.txt paragraph on one long line is shown in a wrapping block."""
    paragraph = "word " * 200
    assert readme_html(paragraph, "README.txt").startswith('<pre class="prose">')


def test_markdown_readme_is_not_prose() -> None:
    """Markdown READMEs are rendered, not shown as a prose block."""
    assert 'class="prose"' not in readme_html("Some *text*", "README.md")


def test_page_css_wraps_prose_blocks() -> None:
    """The page template wraps ``pre.prose`` but keeps its line breaks."""
    page = html_page(prose_html("text"))
    rule = re.search(r"pre\.prose\s*\{([^}]*)\}", page)
    assert rule is not None
    assert "white-space: pre-wrap" in rule.group(1)
    assert "overflow-wrap: anywhere" in rule.group(1)


def test_code_blocks_still_scroll() -> None:
    """Code blocks keep ``white-space: pre``, so code is never wrapped."""
    assert re.search(r"pre code\s*\{[^}]*white-space: pre;", html_page(""))
