"""The skills' web guidance: a complete WebView example, standalone HTML, and no
names Toga doesn't have (#364)."""

import ast
import re
import textwrap
from pathlib import Path

ROOT = Path(__file__).parent.parent
SKILLS = [
    ROOT / "skills/mypystub-script/SKILL.md",
    ROOT / "skills/mypystub-app/SKILL.md",
]
MISSING_NAMES = ["load_html", "set_html", "load_string", "load_data", "set_source"]


def blocks(path: Path, language: str) -> list[str]:
    text = path.read_text(encoding="utf-8")
    return re.findall(rf"```{language}\n(.*?)```", text, re.DOTALL)


def test_no_skill_names_a_webview_method_that_does_not_exist() -> None:
    for path in SKILLS:
        text = path.read_text(encoding="utf-8")
        for name in MISSING_NAMES:
            # Named only in the warning that they don't exist, never as a call
            for match in re.finditer(rf"\.{name}\(", text):
                raise AssertionError(f"{path.name} calls .{name}()")


def test_the_webview_example_is_a_complete_script_with_main() -> None:
    examples = [b for b in blocks(SKILLS[0], "python") if "WebView" in b]
    assert examples, "the script skill has no WebView example"
    code = textwrap.dedent(examples[0])
    tree = ast.parse(code)
    names = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    assert {"build", "main"} <= names
    assert "set_content(" in code
    assert '__name__ == "__main__"' in code
    assert "mypystub" not in code


def test_standalone_html_is_one_complete_page() -> None:
    script_blocks = blocks(SKILLS[0], "html")
    assert script_blocks, "the script skill has no standalone HTML example"
    page = script_blocks[0]
    assert page.lstrip().lower().startswith("<!doctype html>")
    assert not re.search(r'<(script|link)[^>]+(src|href)="https?://', page)
    assert "import " not in page.split("<script>")[0]  # not a Python file
