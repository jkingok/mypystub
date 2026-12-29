---
name: mypystub-app
description: Build or change a Python app made from MyPyStub's project template (or any Toga app meant to run inside MyPyStub), so that it runs both inside the MyPyStub launcher on iOS and Android and as a standalone Briefcase app. Use when working in such a project, or when moving a MyPyStub script into one. For a single-file script to paste into MyPyStub, use the mypystub-script skill instead.
---

# Building a MyPyStub app

MyPyStub runs Python on iPhone, iPad and Android. **New** on its List tab makes
a *project*: a Briefcase app that runs inside MyPyStub as it is, and also
builds on a computer for iOS, Android and the desktop. These are the rules for
writing the app so that all of these keep working.

## Start from the project New makes

**Never write a project from nothing**, and never run `briefcase new` or
`briefcase convert`: neither gives the files MyPyStub needs. What you do depends
on whether you can see the project's files:

- **You can** (a folder, a repository, an attached zip): change those files, in
  place, by the rules below.
- **You can't** (a chat with nothing attached): tell the person to make one
  first, with **New** on MyPyStub's List tab, a name, then **Project**. Then
  give only `src/<package>/app.py` whole, plus any modules and tests you add,
  each headed with its path. `<package>` is the name they typed in lower case,
  with underscores (`Weather Now` is `weather_now`). Don't write
  `pyproject.toml`, `bootstrap.py` or any other file of the template's from
  memory: if a package is needed, give the one `dependencies = [...]` line and
  say to put it over the one under `[project]`. MyPyStub can't edit files inside
  a project, so they do this in a text editor. An app that fits in one file is
  easier for them as a script (the mypystub-script skill): say so.

## The shape of an app

- `src/<package>/app.py` is the app. Its `main()` is the entry point.
- `main()` **might** run on a worker thread: it does in MyPyStub and in the
  project's own bootstrap, but a standalone build could call it on the main
  thread. So it may block (`input()`, `getpass.getpass()`, long work), and it
  must **build or change the UI only on the main thread**: schedule that with
  `toga.App.app.loop.call_soon_threadsafe(build, app)`, which is right from
  either thread.
- A `main()` that returns without having shown a screen means the app has
  finished. An exception from it is shown with its traceback.
- Moving a MyPyStub script in: its `# /// script` block's `dependencies` and
  `requires-python` go in `[project]` in `pyproject.toml`, and its body goes
  in `main()` (see the project README, "From a script").

## Three kinds of app

Pick one; they can't be mixed in one screen.

1. **Console:** reads stdin and writes stdout and stderr (`print()`,
   `input()`, `getpass()`). MyPyStub shows them in its Script view, and so does
   the project's bootstrap. **There is no terminal:** no `curses`, no `rich`
   layouts, live displays or progress bars, no cursor movement or ANSI
   colour. Write plain lines; input arrives a line at a time.
2. **A Toga UI:**
   - **If `toga.App.app` exists** (MyPyStub, or the project's bootstrap),
     *take over* its main window: set `app.main_window.content` and `title`.
   - **If it doesn't**, the app is on its own: make a `toga.App` with a
     `startup` that builds the screen, and call its `main_loop()`.
   - **The takeover protocol:** if `main_window` has a `content_stack` (a
     list), build your screen first, then push `(window.title, window.content)`
     onto it and show yours (so a screen that fails to build leaves MyPyStub's
     as it was), and on Back pop and restore. Don't hold `main()` open with a
     `threading.Event`: the run lasts until your screen is popped. Without a
     `content_stack` there's nothing to go back to: show no Back. It is plain
     Toga, so the app needs no MyPyStub API.
   - **Back is the platform's on iOS and Android:** the ‹ in the navigation
     bar, or Android's Back gesture, from `togax_jkingok.back` (see below).
     Show a **Back** button of your own only where that isn't available, never
     both. The template's `app.py` shows how.
3. **Web-based ("Positron"):** the UI is HTML, CSS and JavaScript in a
   `toga.WebView` that takes over the window as in 2. Give the page with
   `webview.set_content("http://localhost/", html)` (the WebView's constructor
   takes `content=` too), or serve the files with a small server
   (`http.server` on `127.0.0.1`, port 0, on a daemon thread) and set the
   WebView's `url` to it: a WebView shows only `http://` and `https://` URLs,
   never `file://`. `load_html`, `set_html` and `load_string` don't exist.
   A page with no Python behind it can be a single standalone `.html` file
   instead; MyPyStub shows that as a web page.

## What the code may use

- **Standard Python, Toga, `togax_jkingok` (below), Rubicon (iOS) and
  Chaquopy's `java` (Android).** Never `import mypystub`: the app must run without the launcher.
- **Only the part of Toga that iOS, Android and the desktop all have.**
  Check each widget in Toga's backend docs before using it: `Table` and
  `Tree`, for instance, aren't on iOS (use `DetailedList`).
- **Anything neither Toga nor `togax_jkingok` has goes in a platform-guarded
  bridge:** one small module per feature, with the native code inside
  `if sys.platform == "ios":` (Rubicon, `toga_iOS.libs`; `ObjCClass` only for
  classes `toga_iOS.libs` doesn't provide) and
  `if sys.platform == "android":` (`from java import jclass`),
  and a plain fallback everywhere else, so it imports and does something
  sensible on every platform.
- **Dependencies:** pure-Python packages where feasible. Otherwise a package
  must have binary wheels for **both iOS and Android on PyPI**. Nothing that
  needs a compiler or a separate executable at install time.

## togax_jkingok: phone features Toga lacks

[`togax_jkingok`](https://github.com/jkingok/togax-jkingok) is a plain Toga
extension that MyPyStub bundles and the template's `pyproject.toml` already
requires. **Use `back` for every screen that can go back**, and the rest where
it fits, before writing native code or a widget of your own:

| Use | For |
|---|---|
| `back` | Back where the platform puts it: iOS's bar button, Android's system Back |
| `SafeArea`, `SafeColumn` (`Insets`) | A screen's outer box, clear of the notch, home indicator and keyboard |
| `OrientationBox` | Two widgets: stacked in portrait, side by side in landscape |
| `Collapsible` | A section whose heading shows or hides it |
| `EditableList` | A list with buttons to add, edit, delete and reorder |
| `LabelledProgress`, `LabelledActivity`, `LabelledSelection` | A control with its label or count beside it |
| `clipboard` | `write_text(text)`; `await read(folder)` for copied text or a file |
| `share` | `share_file(path)`: the share sheet, or the file manager on a desktop. On Android, only a small text file unless `android_uri` is given |
| `relayout`, `relayout_on_resize`, `refresh_on_new_width` | Laying content out again when Toga doesn't, as after rotation |
| `detailed_list` | `tint_icon` (row icons in the text's colour), `clear_selection` |
| `use_detailed_list`, `use_sized_tabs` (`tabs`), `use_scene_window` | Backend fixes. MyPyStub has already applied them; only an app of its own calls the first two, before its first such widget. Importing the package does the third |
| `incoming` | Files (and text, on Android) other apps send the app. An app of its own must also declare what it opens (see the package's README). Inside MyPyStub, a handler a script sets gets what's shared until its run ends |

Everything but `back`, `clipboard`, `share`, `detailed_list`, `tabs` and
`incoming` (modules) is imported by name: `from togax_jkingok import SafeColumn`.

**Back, for each screen:**

1. Import it optionally (`except ImportError:` leaves `back = None`), and add
   your own Back button only if `back` is None or `back.system_back()` is false.
2. Once the screen shows, call
   `remove = back.add_handler(app, showing, go_back)`, then `back.update()`.
   `showing()` says whether this screen is the one on show; `go_back()` returns
   whether it went back. The handler added last is asked first, so a deeper
   screen's comes before this one's, and this one's before MyPyStub's.
3. When it's popped, call `remove()` and `back.update()`.

- **On its own, the app has no `content_stack`.** To open deeper screens there,
  make one after the first screen shows (`window.content_stack = []`) and push
  to it: the bootstrap's Android Back pops that stack, and your handlers serve
  iOS. The bootstrap's Restart calls `main()` again with that stack still on
  the window, so remember that it's yours: empty it, and show no Back on the
  first screen.
- **Without the template's bootstrap,** call `back.prepare()` before making the
  `toga.App`, or Android's Back won't reach your handlers. Never call it when
  `toga.App.app` already exists.
- **An older project** may lack the requirement, or have an earlier tag. Add
  `"togax-jkingok @ git+https://github.com/jkingok/togax-jkingok@v0.3.0"` to the
  app's `requires` in `pyproject.toml` (it isn't on PyPI). Inside MyPyStub its
  bundled copy is used, whatever the tag.

## The platforms

- **iOS and Android:** no `subprocess`, `os.system`, `multiprocessing` or
  anything else that starts a process, and no separate executables. Each app
  is **sandboxed**: it sees its own folders, not the rest of the device.
  Threads work. Network access works, but ask for nothing the user hasn't
  allowed (see the permissions under `pyproject.toml` below).
- **Android** runs Python through Chaquopy; Back is the system's Back gesture.
  In MyPyStub it goes to `togax_jkingok.back`'s handlers; in the built app the
  bootstrap sends it through `content_stack`.
- **Desktop (macOS, Windows, Linux):** everything above still applies, so that
  the same code runs on the phones. Platform features need a fallback here,
  not a crash.

## Files

**File access is sandboxed. Don't assume the app's own files are writable:**
inside MyPyStub the Examples are read-only, and on a phone the app's folder
can't be written. Write to `toga.App.app.paths.data` (kept), `paths.cache`
(may be cleared) or `paths.config`, creating the folder first
(`mkdir(parents=True, exist_ok=True)`). Read the app's own resources relative
to `__file__`.

## Files you must not edit

They're shared with MyPyStub, and updating the project replaces them:

- `src/<package>/bootstrap.py` and `src/<package>/__main__.py`
- `src/<package>/hooks.py`, `script_tab.py`, `run_status.py` and `logfile.py`
- `android/java/` and `generate_icons.py`
- `tests/<package>.py`, which starts pytest for `briefcase dev --test`
- this skill, `.claude/skills/mypystub-app/SKILL.md`

## `pyproject.toml` and Briefcase

Edit the file that's there, a line at a time, keeping its comments; never
regenerate it. Two programs read it. **MyPyStub** reads only `[project]` and
`[tool.stub_launcher]`. **Briefcase** reads `[project]` and `[tool.briefcase]`,
and adds `[project]`'s `dependencies` to the app's `requires` itself.

| To | Do |
|---|---|
| Add a package | Add it to `dependencies` under `[project]`, and only there. In a `requires` it would be missing inside MyPyStub |
| Add one for a single platform | The same, with a marker: `"name; sys_platform == 'android'"` (or `'ios'`) |
| Add a development tool | `[dependency-groups]` `dev` (`uv add --dev name`), never `dependencies` |
| Change the description, author, licence, version or `requires-python` | Edit it under `[project]`; don't repeat it under `[tool.briefcase]` |
| Change the icon | Replace `assets/src_icon.png` and run `uv run generate_icons.py`; leave the `icon` keys alone |
| Ask for a permission | A cross-platform `permission.<name>` line in the app's table: `camera`, `microphone`, `photo_library`, `coarse_location`, `fine_location`, `background_location` or `bluetooth`, with the reason the user is shown. Remove those the app doesn't use |
| Declare something else a platform needs | Only when the code uses it: add an `info."Key"` line for iOS, or to the Android manifest text, without changing what's there |
| Rename the app, or change its bundle | Don't edit it: `name`, `bundle`, `formal_name`, `display_name`, the table names and `entry_point` are repeated in `bootstrap.py` and `android/java/`. Make a new project with New, which asks for them, and move `app.py`, your modules, tests and `dependencies` there |

**Leave everything else alone,** even if it looks old or odd: the `requires`
lists (Toga comes from a git branch on purpose, the one MyPyStub has; don't swap
it for a PyPI version), `sources`, `test_sources`, and the Gradle, manifest and
Debian settings. The one exception is a missing or older `togax-jkingok` (see
above). Don't add a `[build-system]`: the project isn't built as a package. If
Briefcase or pip fails on a line you didn't write, tell the person what it said
rather than rewriting the file.

**Briefcase's output isn't source.** Never edit anything in `build/`: it's
generated from `pyproject.toml` and `src/`. After a change:

- code only: `briefcase run iOS -u` (or `android -u`); `briefcase dev` needs
  nothing.
- `dependencies`: add `-r` (`briefcase dev -r`, `briefcase run iOS -u -r`).
- permissions, `info` or the Android settings: `briefcase create iOS` (or
  `android`) again, since an update doesn't redo those.

## Conventions

- Type hints on all functions; docstrings on public modules, classes and
  functions; lines of at most 88 characters; `ruff` for lint and format.
- Log with `logging.getLogger(__name__)`; `print()` is the app's output.
- Tests with `pytest` in `tests/`.
- Keep `app.py` readable on a phone: about 300 lines. Past that, split it into
  modules in the same package.

## Checking your work

- `briefcase dev` runs it on the computer; `uv run pytest` runs the tests, and
  `uv run ruff check .` the lint.
- To try it in MyPyStub, share the project folder to the phone (or copy it,
  and use **Paste** on the List tab), then tap it.
- Check it both ways: inside MyPyStub (Back is the platform's on a phone, with
  no second button on the screen, and returns to the launcher) and standalone
  (no Back on the first screen).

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
