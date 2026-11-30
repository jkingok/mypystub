"""A web page's JavaScript console, read into the Script tab (#372)."""

import json

from mypystub import web_console


def test_the_shim_goes_first_in_the_head() -> None:
    page = "<!doctype html><html><head><title>T</title></head><body></body></html>"
    out = web_console.with_console(page)
    assert out.index(web_console.BUFFER) < out.index("<title>")
    assert out.startswith("<!doctype html><html><head><script>")


def test_without_a_head_it_goes_after_html_or_first() -> None:
    assert web_console.with_console("<html><p>x</p></html>").startswith(
        "<html><script>"
    )
    assert web_console.with_console("<p>x</p>").startswith("<script>")


def test_drain_empties_the_list_in_place() -> None:
    # The shim holds on to the list, so draining mustn't replace it
    assert "splice(0, queue.length)" in web_console.DRAIN
    assert f"window.{web_console.BUFFER} =" not in web_console.DRAIN


def test_parse_reads_each_backends_shape() -> None:
    taken = [{"level": "log", "text": "hi"}, {"level": "error", "text": "boom"}]
    expected = [
        web_console.Message("log", "hi"),
        web_console.Message("error", "boom"),
    ]
    as_json = json.dumps(taken)
    assert web_console.parse(as_json) == expected  # the string itself
    assert web_console.parse(json.dumps(as_json)) == expected  # encoded again
    assert web_console.parse(taken) == expected  # already decoded


def test_parse_tells_a_missing_shim_from_nothing_new() -> None:
    assert web_console.parse(None) is None
    assert web_console.parse("null") is None
    assert web_console.parse("[]") == []
    assert web_console.parse("not json") == []
    assert web_console.parse(object()) is None  # iOS's NSNull


def test_lines_mark_all_but_plain_output() -> None:
    assert web_console.Message("log", "hi").line() == "hi\n"
    assert web_console.Message("warn", "careful").line() == "warn: careful\n"
    assert web_console.Message("error", "boom").is_error
    assert not web_console.Message("info", "fyi").is_error


def test_no_string_in_the_shim_breaks_across_lines() -> None:
    # A newline inside a JavaScript string is a syntax error, and the whole
    # shim then fails silently: "\n" must reach the page escaped
    assert '"\n"' not in web_console.SHIM
    assert '"\\n"' in web_console.SHIM


def test_a_single_pages_address_is_shortened() -> None:
    android = (
        "ReferenceError: f is not defined\n"
        "    at data:text/html,%3C%21doctype%20html%3E%3Cscript%3E:45:43"
    )
    assert web_console.tidy(android) == (
        "ReferenceError: f is not defined\n    at page:45:43"
    )
    assert web_console.tidy("@https://mypystub.invalid/:45:43") == "@page:45:43"
    assert web_console.tidy("at http://127.0.0.1:8000/app.js:3:1") == (
        "at http://127.0.0.1:8000/app.js:3:1"
    )


def test_the_page_keeps_its_line_numbers() -> None:
    page = "<!doctype html>\n<html><head>\n<title>T</title></head>\n<body>x</body>\n"
    out = web_console.with_console(page)
    assert out.count("\n") == page.count("\n")
    # One line can't hold a // comment: it would hide the rest of the shim
    assert "//" not in web_console.SHIM_LINE.replace("://", "")
