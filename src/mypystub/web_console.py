"""A web page's JavaScript console, for the Script tab (#372).

Toga has no way for a page to call into Python, but every backend can run
JavaScript and return its result. So a small script (:data:`SHIM`) keeps the
page's console messages, uncaught errors and unhandled promise rejections in
a list, and the launcher empties it now and then with :data:`DRAIN`.

Free of Toga imports, so it can be unit tested on desktop.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

# The list the page keeps messages in, until the launcher takes them
BUFFER = "__mypystub_console"

# Wraps console.* and listens for errors. Installs once, however often it runs.
SHIM = f"""(function () {{
  if (window.{BUFFER}) return;
  var queue = window.{BUFFER} = [];
  function described(error) {{  /* Chrome's stack starts with the message */
    var message = String(error), stack = error.stack || "";
    return stack.indexOf(message) === 0 ? stack : message + (stack ? "\\n" + stack : "");
  }}
  function text(value) {{
    if (value instanceof Error) return described(value);
    if (typeof value === "string") return value;
    try {{ return JSON.stringify(value); }} catch (e) {{ return String(value); }}
  }}
  function keep(level, values) {{
    queue.push({{level: level, text: Array.prototype.map.call(values, text).join(" ")}});
    if (queue.length > 500) queue.shift();
  }}
  ["log", "info", "debug", "warn", "error"].forEach(function (level) {{
    var original = console[level];
    console[level] = function () {{
      keep(level, arguments);
      if (original) original.apply(console, arguments);
    }};
  }});
  window.addEventListener("error", function (event) {{
    if (event.error instanceof Error) {{
      keep("error", [described(event.error)]);
      return;
    }}
    var where = event.filename ? " (" + event.filename + ":" + event.lineno + ")" : "";
    keep("error", [event.message + where]);
  }});
  window.addEventListener("unhandledrejection", function (event) {{
    keep("error", ["Unhandled promise rejection: " + text(event.reason)]);
  }});
}})();"""

# Takes the messages kept so far. null if the shim isn't installed yet.
DRAIN = f"""(function () {{
  var queue = window.{BUFFER};
  if (!queue) return null;
  // Emptied in place: the shim keeps adding to this same list
  return JSON.stringify(queue.splice(0, queue.length));
}})();"""

ERROR_LEVELS = frozenset({"warn", "error"})

# Where a single page says its script is: Android names it by its whole data:
# URL (the page, percent-encoded), iOS by its root (ui_web.PAGE_ROOT). Either
# is shown as "page", keeping the :line:column after it.
_PAGE_ADDRESS = re.compile(
    r"(?:data:text/html[^\s)]*?|https://mypystub\.invalid/)(?=:\d+:\d+)"
)


def tidy(text: str) -> str:
    """`text` with a single page's long address shortened to "page"."""
    return _PAGE_ADDRESS.sub("page", text)


_HEAD = re.compile(r"<head(\s[^>]*)?>", re.IGNORECASE)
_HTML = re.compile(r"<html(\s[^>]*)?>", re.IGNORECASE)


@dataclass(frozen=True)
class Message:
    """One console message: its level (log, info, debug, warn, error) and text."""

    level: str
    text: str

    @property
    def is_error(self) -> bool:
        """Warnings and errors go to the Script tab's error pane."""
        return self.level in ERROR_LEVELS

    def line(self) -> str:
        """The message as a line for the Script tab."""
        prefix = "" if self.level in ("log", "info") else f"{self.level}: "
        return f"{prefix}{self.text}\n"


# The shim on one line, so a page's own line numbers in errors stay as written
SHIM_LINE = " ".join(line.strip() for line in SHIM.splitlines())


def with_console(html: str) -> str:
    """`html` with the shim as its first script, so it sees the page's start.

    It goes on the line of the ``<head>`` (or ``<html>``) tag, as one line,
    so the page's lines keep their numbers.
    """
    tag = f"<script>{SHIM_LINE}</script>"
    for pattern in (_HEAD, _HTML):
        if found := pattern.search(html):
            return html[: found.end()] + tag + html[found.end() :]
    return tag + html


def parse(result: object) -> list[Message] | None:
    """The messages from :data:`DRAIN`'s result; None if the shim is missing.

    Backends return the JavaScript value as they see fit: the JSON string, or
    that string already decoded; null is None, or on iOS an NSNull.
    """
    if result is None or not isinstance(result, (str, list)):
        return None  # iOS gives JavaScript's null as an NSNull
    data = result
    if isinstance(result, str):
        try:
            data = json.loads(result)
        except ValueError:
            return []
        if isinstance(data, str):  # Android hands back a JSON-encoded string
            try:
                data = json.loads(data)
            except ValueError:
                return []
    if data is None:
        return None
    if not isinstance(data, list):
        return []
    messages = []
    for item in data:
        if isinstance(item, dict):
            messages.append(
                Message(str(item.get("level", "log")), tidy(str(item.get("text", ""))))
            )
    return messages
