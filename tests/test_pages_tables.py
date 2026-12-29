"""Markdown tables render in READMEs and Help, and fit a phone's screen."""

import re

import pytest

from mypystub.pages import help_html, html_page, readme_html

TABLE = "| Name | Size |\n|:-----|-----:|\n| a.py | 12 |\n"


def test_readme_table_is_rendered() -> None:
    """A pipe table becomes an HTML table, with its column alignment."""
    body = readme_html(TABLE, "README.md")
    assert "<table>" in body
    assert '<th style="text-align: left;">Name</th>' in body
    assert '<td style="text-align: right;">12</td>' in body
    assert "|" not in body


def test_help_table_is_rendered() -> None:
    """The app's own pages can use tables too."""
    assert "<table>" in help_html(TABLE)


def test_table_right_after_text_is_rendered() -> None:
    """As on GitHub, a table needs no blank line before it."""
    body = readme_html(f"The files:\n{TABLE}", "README.md")
    assert "<p>The files:</p>" in body
    assert "<table>" in body


@pytest.mark.parametrize("fence", ["```", "~~~"])
def test_table_in_code_block_stays_code(fence: str) -> None:
    """A table shown as an example in a code block is left exactly as written."""
    body = readme_html(f"{fence}\nThe files:\n{TABLE}{fence}\n", "README.md")
    assert "<table>" not in body
    assert "The files:\n| Name | Size |\n|:-----|-----:|" in body


def test_text_with_pipes_is_not_a_table() -> None:
    """Pipes without a delimiter row under them stay ordinary text."""
    body = readme_html("Run:\na | b\nc | d", "README.md")
    assert body == "<p>Run:\na | b\nc | d</p>"


def test_table_cells_are_untrusted() -> None:
    """Raw HTML and unsafe links in a README's cells are still made safe."""
    body = readme_html(
        "| A | B |\n|---|---|\n| <script>x</script> | [y](javascript:z) |\n",
        "README.md",
    )
    assert "<script>" not in body
    assert "javascript:" not in body


def test_wide_tables_scroll_in_their_own_box() -> None:
    """A wide table scrolls sideways by itself, so the page doesn't."""
    body = readme_html(f"Before\n\n{TABLE}\nAfter", "README.md")
    assert re.search(r'<div class="table-scroll">\s*<table>', body)
    assert body.index("</table>") < body.index("</div>") < body.index("After")
    rule = re.search(r"\.table-scroll\s*\{([^}]*)\}", html_page(body))
    assert rule is not None
    assert "overflow-x: auto" in rule.group(1)
