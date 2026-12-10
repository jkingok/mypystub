---
name: mypystub-script
description: Write something a person can paste into MyPyStub on iPhone, iPad or Android in one go. A web page, form, calculator or chart with no Python behind it is a single standalone .html file, pasted with Paste and shown as a web page. A Python script (PEP 723 inline metadata) runs as it is in MyPyStub and with `uv run` on a computer. Use when someone asks for a MyPyStub script, prototype, web page or small app. For a multi-file Briefcase project, use the mypystub-app skill instead.
---

# Writing a MyPyStub script

MyPyStub runs Python scripts on iPhone, iPad and Android. Someone copies a
script, taps **Paste** on MyPyStub's List tab, and taps the new row to run it.
The same file also runs on a computer with `uv run name.py`. Write the whole
script in one go, so it can be copied and pasted without changes.

## What to hand over

- **Decide first: a page or a script?** If it's a web page and needs no
  Python (no files, no computation the page can't do in JavaScript), hand
  over **the HTML itself**, in one `html` code block, ready to paste. Don't
  write a Python WebView wrapper for a page: that's more code for the same
  result. Only write a script when Python does the work.
- **One file**, given in full in a single code block (`html` or `python`): no
  placeholders, nothing elided, nothing to fill in.
- Say in a sentence what it does and that it's pasted with **Paste**.
- **Compact.** No dead code, no repeated blocks, no comments that only restate the code.

## The file's shape

```python
# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "toga",
# ]
# ///
"""Tip calculator: split a bill and add a tip.

Anything after the first line is more detail. The first line is the
subtitle MyPyStub shows under the script's name.
"""

import toga

# ... functions and classes ...


def main() -> None:
    """Run it."""
    ...


if __name__ == "__main__":
    main()
```

- **The `# /// script` block comes first** (PEP 723): `requires-python`, and
  `dependencies` listing every package the script imports that isn't in the
  standard library, Toga included, so `uv run` can install them on a computer.
  MyPyStub installs them on first run.
- **The module docstring's first line** is a short description.
- **Nothing runs on import**: all the work is in `main()`, called from the
  `if __name__ == "__main__":` block. MyPyStub runs the file as `__main__`.

## Three kinds of script

1. **Console:** `print()`, `input()` and `getpass.getpass()`. MyPyStub shows
   them in its Script view, but **there is no terminal:** no `curses`, no
   `rich` layouts, live displays or progress bars, no cursor movement or ANSI
   colour. Write plain lines; input arrives a line at a time. No Toga needed.
2. **A Toga UI.** In MyPyStub the script runs on a worker thread inside an app
   that already exists (`toga.App.app`); on a computer there's no app yet.
   Handle both, in plain Toga:

   ```python
   from typing import Any

   import toga


   def build(app: toga.App) -> None:
       """Make the screen. Runs on the app's main thread."""
       window = app.main_window
       assert isinstance(window, toga.MainWindow)
       # MyPyStub keeps a stack of screens; push its screen to go back to
       stack: list[Any] | None = getattr(window, "content_stack", None)

       def back(widget: toga.Widget) -> None:
           if stack:
               window.title, window.content = stack.pop()

       screen = toga.Column(
           margin=8,
           children=[
               toga.Button(
                   "‹ Back",
                   on_press=back,
                   visibility="visible" if stack is not None else "hidden",
               ),
               toga.Label("Hello"),
           ],
       )
       # Push only once the screen is built: if building fails, MyPyStub's
       # screen stays as it was, and the run ends with the error
       if stack is not None:
           stack.append((window.title, window.content))
       window.title = "Tip calculator"
       window.content = screen


   class Standalone(toga.App):
       """The app, when the script runs on its own (`uv run` on a computer)."""

       def startup(self) -> None:
           self.main_window = toga.MainWindow()
           build(self)


   def main() -> None:
       app = toga.App.app
       if app is not None:
           # Inside MyPyStub: change the screen on the main thread
           app.loop.call_soon_threadsafe(build, app)
       else:
           Standalone("Tip calculator", "org.example.tipcalculator").main_loop()
   ```

   Every change to widgets from another thread goes through
   `app.loop.call_soon_threadsafe(...)`; event handlers already run on the
   main thread. Long work goes on a `threading.Thread`, never in a handler.
3. **A web page (HTML, CSS and JavaScript).** Two ways, and pick the first
   that fits:
   - **Standalone HTML, no Python:** if the page needs no Python (a calculator,
     a form, a chart, a reference), give **one `.html` file** in a single
     `html` code block, not a Python script. The file must be complete: its
     CSS and JavaScript inline, no remote scripts or stylesheets, no
     `import`s. Someone saves it as text and pastes it with **Paste**, which
     recognises HTML and keeps the `.html` name; the List then shows it as a
     web page and it opens with its own Back. Say so in one sentence.

     ```html
     <!DOCTYPE html>
     <html><head><meta name="viewport" content="width=device-width, initial-scale=1">
     <style>body { font-family: -apple-system, sans-serif; margin: 16px; }</style>
     </head><body>
     <h1>Tip calculator</h1>
     <label>Bill <input id="bill" type="number" value="40" min="0"></label>
     <label>Tip % <input id="pct" type="number" value="15" min="0"></label>
     <p id="out"></p>
     <script>
     function update() {
       const bill = parseFloat(document.getElementById("bill").value) || 0;
       const pct = parseFloat(document.getElementById("pct").value) || 0;
       const tip = bill * pct / 100;
       document.getElementById("out").textContent =
         "Tip " + tip.toFixed(2) + ", total " + (bill + tip).toFixed(2);
     }
     document.querySelectorAll("input").forEach((i) => i.addEventListener("input", update));
     update();
     </script>
     </body></html>
     ```
   - **HTML with Python behind it:** a script with the `toga` WebView, as in
     the example below. Use only the names in *The WebView API* below.

   ```python
   from typing import Any

   import toga

   PAGE = """<!DOCTYPE html>
   <html><head><meta name="viewport" content="width=device-width, initial-scale=1">
   <style>body { font-family: -apple-system, sans-serif; margin: 16px; }</style>
   </head><body>
   <h1>Pick a colour</h1>
   <input id="pick" type="color" value="#3366cc">
   <p id="out">No colour yet.</p>
   <script>
   document.getElementById("pick").addEventListener("input", (e) => {
     document.getElementById("out").textContent = "You picked " + e.target.value;
   });
   </script>
   </body></html>"""


   def build(app: toga.App) -> None:
       """Make the screen. Runs on the app's main thread."""
       window = app.main_window
       assert isinstance(window, toga.MainWindow)
       stack: list[Any] | None = getattr(window, "content_stack", None)

       def back(widget: toga.Widget) -> None:
           if stack:
               window.title, window.content = stack.pop()

       web = toga.WebView(flex=1)
       screen = toga.Column(
           children=[
               toga.Button(
                   "‹ Back",
                   on_press=back,
                   visibility="visible" if stack is not None else "hidden",
               ),
               web,
           ],
       )
       if stack is not None:  # pushed once the screen is built
           stack.append((window.title, window.content))
       window.title = "Colour picker"
       window.content = screen
       web.set_content("http://localhost/", PAGE)


   class Standalone(toga.App):
       """The app, when the script runs on its own (`uv run` on a computer)."""

       def startup(self) -> None:
           self.main_window = toga.MainWindow()
           build(self)


   def main() -> None:
       app = toga.App.app
       if app is not None:
           app.loop.call_soon_threadsafe(build, app)
       else:
           Standalone("Colour picker", "org.example.colourpicker").main_loop()


   if __name__ == "__main__":
       main()
   ```

   ### The WebView API

   Only these exist in the Toga this app bundles:
   - `toga.WebView(url=..., content=..., flex=...)`: the constructor. `content`
     is HTML, `url` is an `http://` or `https://` address.
   - `webview.set_content(root_url, html)`: show HTML, as the page at
     `root_url` (use `"http://localhost/"`). It returns nothing.
   - `webview.load_url(url)`: go to a URL. It's a coroutine, so call it with
     `await` from an `async` handler, or use `webview.url = ...`.
   - `webview.evaluate_javascript(script, on_result=None)`: run JavaScript in
     the page; `on_result` gets the value.
   - `webview.on_navigation_starting` and `on_webview_load`: handlers.

   These **don't exist**, and calling them fails: `load_html`, `set_html`,
   `load_string`, `load_data`, `set_source`, `html`. A web page is given with
   `set_content`, not with a file path: a WebView shows no `file://` URL.

   To serve several files instead of one HTML string, run `http.server` on
   `127.0.0.1` (port 0) in a daemon thread, and set `webview.url` to it.

## Limits (iOS and Android)

- **Only the part of Toga that iOS, Android and the desktop all have.** No
  `Table` or `Tree` (use `DetailedList`); check a widget's iOS and Android
  support in Toga's docs before using it.
- **No other processes:** no `subprocess`, `os.system`, `multiprocessing` or
  separate executables. Threads are fine.
- **Sandboxed files:** don't assume the script's own folder is writable (an
  example's isn't). Write to `toga.App.app.paths.data` (kept),
  `paths.cache` (may be cleared) or `paths.config`, after
  `mkdir(parents=True, exist_ok=True)`. A console script with no `toga.App.app`
  writes to the current folder, which MyPyStub sets to a writable one.
- **Dependencies:** pure-Python packages where feasible. Otherwise a package
  must have binary wheels for **both iOS and Android on PyPI**. Nothing that
  needs a compiler.
- **Platform features** (iOS through Rubicon and `toga_iOS.libs`, Android
  through `from java import jclass`) go inside `if sys.platform == "ios":` or
  `== "android":`, with a plain fallback for everything else.
- **Never `import mypystub`.** The script must run on its own too.

## Before handing it over

- **The file calls `main()`** from its `if __name__ == "__main__":` block, and
  does no work at import. MyPyStub runs the file as `__main__` and expects
  `main()` to return, having scheduled the screen (`call_soon_threadsafe`);
  don't put `main_loop()` in `main()` for the MyPyStub case.
- **The web choice is right:** a page with no Python is one `.html` file; only
  a page that needs Python uses the WebView script. Neither uses a name from
  the "doesn't exist" list.
- It runs with `uv run name.py` on a computer: the Toga window opens with
  Back hidden, or the console script finishes.
- Inside MyPyStub, Back returns to the launcher, and nothing changes widgets
  off the main thread.
- Type hints and docstrings on functions; lines of at most 88 characters.

## Version notes

- Only features supported by Toga 0.6.0 or later (and on iOS including
  Rubicon-ObjC 0.6.0 or later) can be used. Avoid referencing examples
  from earlier APIs which have been deprecated and removed.
- To change how a Toga widget behaves on one platform, subclass that
  backend's class and register it with `@toga.register_impl("Name")` before
  the first one is made. Don't patch `toga_iOS`, `toga_android` or other
  backend modules or classes in place. Inside MyPyStub, the launcher has
  already registered a few (iOS `OptionContainer`, `DetailedList` on Android
  and macOS); yours replaces it for that widget, with Toga's warning, and is
  undone when the run ends. Subclass Toga's backend class, not the launcher's.
- Toga uses the Material3 theme on Android and tolerating dark mode is
  expected.
