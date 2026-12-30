# MyPyStub

Is a *Python* engine for your iPhone, iPad or Android phone or tablet.

You can run _basic_ Python scripts in an environment where it will allow you answer `input()` and `print()` as
appears in basic examples.

Or a more sophisticated UI using BeeWare's *Toga* can be used.

_There are some important steps to integrating your own Toga script within the limitations of iOS and Android, so I recommend you start with a template: **New** on the List tab._

Simple scripts _might_ work but long running ones can detect the Toga environment and understand that they are initially on a background thread.
They can return to the main thread via the `asyncio` features. A script that shows its own screen doesn't need to stay open: once it pushes MyPyStub's screen onto the window's `content_stack`, the run lasts until Back pops it again.

The app is made up of the following views:

## List

The list opens on two categories:

- **Examples**: sample prototypes built into the app.
- **Documents**: your own scripts and projects. On iPhone and iPad they're in the *On My* (iPhone/iPad) section of *Files* under *MyPyStub*; on Android, under *MyPyStub* in the system Files browser and file pickers (Setup's **Open Documents in Files** opens it there).
- **Where Documents is (Android and Mac).** The Documents category is the app's data folder. Files from older versions stayed where they were, outside it: on Android, turn on Setup's **Show all folders in Files** to reach them in the Files app and move them in; on a Mac they're in your own Documents folder.

Each row is named from what the item says about itself where it can: a project's `display_name` or Briefcase app name, a zipapp's package name, or a web app's own name; otherwise its file name. Rows are sorted by the name shown. Two rows with the same name also show what tells their files apart, such as *App (v1)* and *App (v2)* for `app_v1.py` and `app_v2.py`. A script and a web page with the same file name (`Game.py` and `Game.html`) keep the plain name: their icons tell them apart. The window is titled *Launcher*, or, on the Script tab, with the name of the last script run.

Each row previews what's inside. Tap a folder to open it, and `..` to go back up. Tap a script or project to run it.

Swipe a row for more:

- **Swipe left: Info.** A folder or category shows its README (`README.md`, `README.txt` or `README`) if it has one. A script shows its docstring, dependencies, inline metadata and highlighted source; long scripts fold after the first 300 lines. A project shows what its `pyproject.toml` declares: version, authors, dependencies, entry points, links, README, licence and changelog. Raw HTML in these files is shown as text, and web links open in your browser.
- **Swipe right: Setup** on a folder or category sets the environment variables and working folder that everything inside it inherits, on the same page. Setup on a script or project sets its command-line arguments and environment variables. Arguments keep the order you give them; select one and use ⤒ ↑ ↓ ⤓ to move it to the top, up, down or to the bottom. In both lists, + adds, ✎ edits and ⌫ deletes. Environment variables are listed A–Z, since their order doesn't matter. Their names can use only letters, digits and `_`, and can't start with a digit (like `MY_SETTING`), so a shell could use them too. Each section (**Arguments**, **Environment**, **Backup versions**) has a switch that folds it away, and the sections scroll while the buttons stay along the bottom. **Working folder** is where the script reads and writes files with relative names (its current directory): the script's own folder, a folder of its own in the app's cache, or a folder in Documents. The script itself still runs from where it is (`__file__` is unchanged). Swipe right on **Examples** or **Documents** to set what everything in them inherits: the Examples, which can't be changed, use the cache unless you choose otherwise. The cache may be cleared, so keep anything worth keeping in Documents. Changes are saved as you make them; *Done* goes back. A plain tap runs with these settings. *Share* in the same screen (on a Mac, the share menu; on other computers, it shows the file in its folder) sends the script or zipapp as a file, or a project as a zip that **Paste** on another device unpacks as it was. Your saved arguments and variables aren't sent, and nor are caches, hidden files and build folders.

Rows with nothing to show or run say why.

**Paste** (on iPhone and iPad) adds what you copied to the folder you're looking at in **Documents**. It first shows a preview of what will be added, which is the same page *Info* will show for it afterwards: a script's description, dependencies and source (pasted text too), a zipapp's details, or, for an archive, what it unpacks to (a project's details or a folder's README) followed by its contents. **Cancel** and **Import** are at the top. Import then copies the file, extracts an archive (`.zip`, `.tar`, `.tar.gz`) into one folder, or saves pasted text, asking for a file name when one is needed. Copied text is saved by what it is: Python as `.py`, a web page as `.html`, Markdown as `.md`, JSON as `.json`, a notebook as `.ipynb`, and so on, and the preview says what it looks like. When it can't tell, it asks: end the name you type in `.py`, `.html`, `.md` or another ending to choose, and without one it is saved as `.txt`. A plain text file (`.txt`) can't be imported. The newest paste always has the right name, so saved settings still apply. If something with that name is already there (a script, a zipapp or a project folder), it is backed up first, in a `backups` folder beside it (a script or zipapp is copied; a project folder is zipped), which the device's file browser shows but the list hides. A backup is stamped with the time the new version was pasted, so it is the version that was installed before then. To see backups, swipe the row right for *Setup* and turn on **Backup versions**. Swipe a backup right to restore it, or left to delete it (both ask first); restoring keeps what is current as another backup. *Info* only reads. Pasting exactly what is already there (the same content, folders too) changes nothing.

**Share to MyPyStub**: choose MyPyStub in another app's share sheet to add something without copying it first. It shows the same preview as Paste, and several files shared together are previewed one after another. An iPhone or iPad can share files and folders (for text, copy it, then Paste). Android can share files and text, but not folders (share a zip instead), and its **Open with** offers MyPyStub for documents too.

**Web apps**: a folder with an `index.html` (and no `pyproject.toml`), or a single `.html` file, shows in the list with a 🌐 and opens in the app, and **Back** closes it. A single page is shown as it is; a folder is served from the device itself, so its page can load the files beside it. While it's open, its JavaScript console goes to the **Script** tab: what it logs as output, and its warnings and errors (with where they happened) as errors, or all into the Experimental Console when that's on. If there were errors, **Back** shows the Script tab. Its row takes its description from the page (the manifest of a PWA first, then the `description` or `og:description` meta, else the `<title>`) and its icon the way a browser would: the manifest's icons, `<link rel="icon">` or `apple-touch-icon`, then `/favicon.ico`. Icons are converted to PNG for the list (an SVG is drawn by resvg, where the app has it: not on iPhone or iPad yet, which then use the next icon); an online one is fetched once and kept. Info shows the same details. Links to other sites open in the browser.

Environment variables are inherited. Those set on the Setup tab's **Environment** page reach every run, and a script or project can override them, or add its own, with its own *Setup* (swipe right). A project with several entry points has its own Setup too, with variables but no arguments, which its entry points inherit and can override in turn. Inherited variables are hidden to keep the screen short (the system alone sets dozens): turn on **Show inherited variables** to list them, and the choice carries to every Setup screen. An inherited row has its own icon and shows just the value; select a row and tap **ⓘ** to see where it comes from, such as Setup or the system (the variables the system already sets for this app), and the whole value, which can be too long for the row (a PATH, for instance); editing one sets an override here (blank is allowed, and is different from unsetting), and deleting the override uses the inherited value again. The **⊘** button *unsets* a variable, so it doesn't exist at all when the script runs; a later layer can set it again, and deleting the unset brings back the inherited value.

## Script

This is the input and output of a running app until it takes over the UI itself.

When a script asks a question with `input()`, it asks at the bottom of the Script tab, in place of the status line, and stays above the keyboard. The question and your answer are written to the output too, as a terminal would. `getpass.getpass()` asks with a password field and never shows or logs the password.

Everything the script writes to standard output (`print()`, `sys.stdout`) appears here. What it writes to standard error (`print(..., file=sys.stderr)`, warnings, tracebacks it prints) appears in a separate orange **Errors and warnings** pane, which only shows up once something is written to it. Uncaught errors in the script's threads and callbacks are shown there too. *Hide* tucks it away until the next write. The two panes sit side by side when the Script tab is wider than it is tall, and one above the other otherwise; the keyboard doesn't change this. Colour codes are removed from the text shown here. The Logs tab still gets everything, exactly as written.

When a script has finished and left something here, two buttons appear beside how it ended: **⧉** copies everything in the tab to the clipboard, and **⇪** shares it as a text file, errors and warnings included. They work the same with the **Experimental Console**, and go when the next script starts.

## Logs

This is the Python log messages especially from the startup. You can see a lot of errors from in here, though you may need to click Reload first. The Logs tab reloads and goes to the newest line each time you open it; **↻** reloads it again later, and **⤓** jumps to the newest line from wherever you've scrolled to. **⧉** copies the whole log to the clipboard, ready to paste into a message or an AI chat. **⇪** shares a copy of the log as a text file, to send with a bug report: the share sheet on a phone or tablet, the share menu on a Mac, and the log's folder on other computers.

The log is emptied each time the app starts, so it can't grow without limit. Turn on **Preserve Logs** in the Setup tab to keep it between launches; **⌫**, beside ↻ and ⤓ on this tab, empties the log whenever you like (it asks first), whichever way that switch is set. It doesn't need a restart.

## Settings

The Setup tab has these sections:

- **Environment**: environment variables every script and project inherits (see *Swipe right: Setup* above).
- **Show all folders in Files** (Android only): the system Files app shows only the Documents folder, unless this is on; then it shows all of the app's folders, including the files from before the data folder and the app's own (such as `chaquopy` and `config`, which are best left alone). Off by default. **Restart required:** a Files app that is already open keeps showing what it had, and may say it can't read the folder, so after changing the switch close the Files app (and MyPyStub) from the recent apps screen and open it again.
- **Backup versions**: how many earlier versions to keep of each script, zipapp and project (see **Paste** above), and for how long. There is *No limit* until you choose one. A version is deleted once it is over either limit, but the newest is always kept, however old it is. A choice deletes nothing straight away: it applies when something next gets a new backup, and to everything in Documents the next time the app starts. Backups of something you have deleted are left alone.
- **Preserve Logs**: keep the log between launches instead of starting each launch with an empty one. Off by default.
- **Backup** makes one zip of your Documents (scripts, projects, zipapps, web apps) and your settings (Setup, aliases, each script's run settings), and shares it. Installed packages and other downloads aren't included: they come back as they're needed. **Restore**, beside it, takes a backup you've copied in the Files app: it shows what the backup holds, then puts it back. Anything it replaces is kept in a `backups` folder, as with Paste, and it asks before replacing your settings. Only a MyPyStub backup is accepted.
- **Experimental Console**: from the next run, show the Script tab in [toga-console](https://github.com/beeware/toga-console), BeeWare's console widget: output and errors (in red) in one scrolling view, which you can type into for the whole run, as at a terminal: each line you enter goes to the script's standard input, so `input()` and reading `sys.stdin` work as they would there (Ctrl-D ends the input, Ctrl-C interrupts a script waiting for it). `getpass()` still uses its password field, so a password isn't shown. While a script runs, the window's title starts with ⏳, and with ⌨️ while it waits for you to type; then the keyboard comes up once (tap the title to put it away, and the console to bring it back). The status line below is hidden while the script runs, since the title shows its state, and comes back to say how it ended. A script that shows its own screen keeps its own title. Off by default.
- **Resume where I left off**: whether the app puts you back where you were after the system ended it (see *Picking up where you left off*). On by default.
- **Packages**: everything about the Python and packages in this app, on one page: the Python version, the packages built into the app, your user packages with their size, and the aliases in effect. *Check for updates* does two checks at once, and shows the result as a short line, such as 📦 ✅ up to date · 📱 ⚠️ 4 behind (📦 your packages, 📱 the app: ✅ fine, ⚠️ something to do, ❌ couldn't ask); the page has the detail, and starts the second with a quick question to GitHub: is this the latest released build of the app? If a newer build is out you're told so first, with what's new in it, and the Python and bundled-package comparison is skipped, because the new build is what updates them. A development run isn't compared. It asks [PyPI](https://pypi.org) (through its [JSON API](https://docs.pypi.org/api/json/)) for newer versions of your user packages, and compares the app's Python with [python.org's releases](https://www.python.org/downloads/) (through its [downloads API](https://www.python.org/api/v2/downloads/release/?is_published=true)) and the built-in packages with PyPI. Built-in packages that come from a git repository instead (Toga itself, toga-console) are compared with the newest commit on their branch, asked of GitHub, GitLab or Bitbucket, with a link to what changed. Your own packages installed from a git repository (`name @ git+https://…`) are checked the same way: the app notes the commit it installed, and *Update all* installs the branch again when it has moved on. Answers are kept for the rest of the day, for the version asked about, so checking again the same day asks only about what's new or has changed since; the page shows the last check's results, and when it was, as soon as it opens. If one check can't be made, the other still shows. It asks about each package in turn, so a bar under the status counts through them. *Update all* installs the newer user packages. The app's own Python and packages can only be updated by a new build of the app. *Wipe user packages…* deletes the user packages; prototypes reinstall what they need on their next run, which needs the network.
- **App**: back up your files, or exit back to the launcher you came from.

Nothing is checked online until you tap a button, except what you added with **New › From Internet**, when you run it.

## New scripts and projects

**New**, on the List tab's row of buttons, starts something in the folder you're browsing (in Documents). Type a name, then choose:

- **Script**: one file with a short docstring (its description in the list), an empty dependencies block to add packages to, and a `main()`. It also runs with plain `python`.
- **From AI**: describe what it should do, or leave it empty for the assistant to ask, and choose the skill it should follow: **Script or web page**, or **Briefcase project**. **Copy prompt** copies a prompt for an AI assistant that links to that skill; for an assistant that can't read the web, turn on **Put the skill in the prompt**. **Share skill** gives the skill itself as a file, for an assistant that takes files. Paste the reply with **Paste**. The skills are also in a **Skills** folder in the Files app, which the List doesn't show.
- **From Internet**: adds a project or script from a public URL, and remembers where it came from. The URL can be a project on GitHub, GitLab or Bitbucket (its web page, its Download ZIP link, or pip's `git+https://…@branch#subdirectory=folder`), a file ending in `.py`, `.pyz`, `.html`, `.zip` or `.tar.gz`, or the name of a package on PyPI. **Preview** shows what it is before you **Add** it. Leave the name empty to use its own. Copying a URL and pressing **Paste**, or sharing one as text to MyPyStub on Android, opens this with the URL filled in.
  - Running it later first asks for a newer version, for a few seconds at most; offline, it just runs. If there is one, you choose: *No* runs the copy you have and doesn't ask about that version again.
  - An update keeps files you added or changed, such as a script's saved data, unless the new version changes the same file. The version it replaces is always kept under **Backup versions**.
  - Swipe the row right for *Setup*: **From the internet** shows the URL and version, checks now, turns the check off, or stops following it.
  - A URL that names one version (a commit, or `name==1.0` on PyPI) is never checked. Private repositories aren't supported yet.
- **Project**: a full Briefcase app. Copy the folder to a computer and `briefcase dev`, `briefcase run iOS` or `briefcase run android` build it as it is. Its `app.py` has a `main()` of the same shape as a script's, so a script grows into a project by moving its body there.
  - In MyPyStub, the project's `main()` takes over the window with a **Back** button that returns to the launcher.
  - As an app of its own, its `bootstrap.py` does what MyPyStub does for it: a window with what it prints and a **Restart** button, a log (`app_runtime.log` in its Documents, emptied at each start) and the same Documents folder and permissions as MyPyStub. The Back button is hidden there, as there's nothing to go back to; the output view comes back only on an error, or if the app finishes without showing anything.

On iPhone and iPad there is no "real" exit, except for throwing the app away from the switcher.

This launcher will introspect the `pyproject.toml` to look for a name, description, icon and its dependencies. It will attempt to download pure-Python wheels from [PyPI](https://pypi.org) for any dependencies. _It cannot yet download wheels for packages with binary extensions on iPhone, iPad or Android._

A single-file script can do the same in its [inline script metadata](https://packaging.python.org/en/latest/specifications/inline-script-metadata/) block. Its first docstring line is used as the description if it doesn't set one:

```python
# /// script
# dependencies = ["humanize"]
#
# [tool.stub_launcher]
# display_name = "Weather Now"
# description = "Current local weather."
# icon = "icons/globe.png"
# ///
```

## How your script is run

Scripts run the way `python script.py` runs them: as `__main__`, with `sys.argv[0]` set to the script and the script's folder importable. A project entry point inside a package runs the way `python -m` would, so relative imports work: `src/<package>/__main__.py` like `python -m <package>`, and `src/<package>/app.py` like `python -m <package>.app`. Put the code that starts your script under `if __name__ == "__main__":`. The launcher no longer calls a `main()` function for you.

A run ends when your script returns. If your script takes over the screen, build your screen first, then push the launcher onto `main_window.content_stack` and show yours, and pop it again when the user goes back (the project template does this). The run then ends when it is popped. A takeover that replaces the window content without using the stack can't be detected. An uncaught error from your code, even one raised on the main thread after your script has returned, ends the run as ❌ Failed.

Ways a script can run, each with an example in the Examples category:

- **Plain script**: `print` and `input` use the Script tab. The run ends when the script returns (`basics/hello_world.py`, `basics/hello_you.py`).
- **Long-running script**: keeps working, for example in a loop or waiting on a `threading.Event`; the run lasts until it returns (`threads/countdown.py`).
- **Main-thread work**: Toga widgets must be changed on the app's main thread, so schedule that work with `toga.App.app.loop.call_soon_threadsafe(...)` (`threads/main_thread.py`).
- **Arguments and environment variables**: read `sys.argv` and `os.environ` as usual; set them by swiping right and choosing *Setup* (`basics/args_and_env.py`, `basics/show_args.py`, `basics/show_env.py`).
- **Dependencies**: list them in a PEP 723 block, and they're installed before the first run (`basics/with_dependency.py`).
- **Dependencies from GitHub, GitLab or Bitbucket**: use pip's form, `name @ git+https://github.com/owner/repo` (add `@tag` for a version). pip clones it on a computer; on a phone the same ref is downloaded as an archive, since there's no git there. A repository's web page address (`https://github.com/owner/repo`) won't install with pip,, so it isn't accepted here either.
- **Project folder**: a folder with a `pyproject.toml` and its code under `src/` (`basics/hello_project/`).
- **Entry points**: a project's `[project.scripts]` (console), `[project.gui-scripts]` (GUI) and any other `[project.entry-points.<group>]`. A project with one entry point runs it when tapped. With several, it opens like a folder, one row per entry point. `[tool.stub_launcher] entry_point` overrides them all. A reference such as `pkg.cli:Tool.run` is followed attribute by attribute and called, with `sys.argv[0]` set to the entry point's name; one that names only a module runs it like `python -m`. A console entry point's return value is its exit status. GUI entry points work when they take over the window with `main_window.content_stack`; one that starts its own `toga.App` can't be hosted yet (`projects/two_tools/`).
- **Zipapps**: a `.pyz` file in your folder is listed like a project. It runs its `__main__.py`, or its entry points if its metadata lists them, and Info shows what its metadata says. It is trusted as it is: nothing is checked or unpacked, and a broken one fails when you run it.
- **Taking over the screen**: push onto `main_window.content_stack` and pop on Back; nested screens work too, and the run ends back at the launcher (`takeover/back_button.py`, `takeover/nested_takeover.py`).

Each run gets its own `sys.argv`, environment and working directory (the script's folder, or the project folder), and they are restored afterwards. So are Toga's widget classes: your script shares the launcher's Toga, including a few fixes the launcher registers with `toga.register_impl` (iPad tabs that lay out when first shown, and lists whose long press or right-click shows the actions without selecting the row). A `register_impl` of your own replaces the launcher's for the same widget (Toga warns, and the last one registered is used), and lasts until your run ends. The same goes for handlers you set with `togax_jkingok`: a `back.add_handler`, or an `incoming.on_receive`, which gets what other apps share to MyPyStub while your script runs. Your own modules are reloaded on the next run, so edits take effect without restarting the app.

## Picking up where you left off

The system can end an app in the background whenever it likes, and the app isn't told. So MyPyStub saves *where you were* as you go, and puts you back there next time you open it: the tab, the folder you were browsing, the Setup page that was open, and which of Help, What's New or About was showing. If a folder has been deleted or renamed in the file browser (Files on iPhone and iPad), you go to the nearest folder above it that is still there. The content of the Script and Logs tabs isn't restored.

If a script was running when the app was ended, you're asked once whether to run it again. It is never run without asking. After an update to a new version of the app, nothing is restored, since the app may behave differently. Turn it off with **Resume where I left off** in Setup.

Your own scripts can do the same, in the same way, with nothing specific to MyPyStub: save the little you need to remember **as you go**, in a file in `toga.App.app.paths.data`, and look for it when the script starts. Finding it means the last run was cut short; not finding it means a fresh start. The script isn't told it was resumed. `basics/resume_counter.py` is a small example. Values you already keep in files or settings need nothing extra.

## Packages with compiled parts

The launcher installs your prototypes' dependencies from [PyPI](https://pypi.org) as pure-Python wheels. A pure-Python package that has no wheel, only source, is built on the device with its own build backend, which takes a little longer. Packages with compiled (binary) parts need a wheel built specifically for iOS or Android, which most projects don't publish yet. BeeWare tracks which packages have one in its [mobile wheels](https://beeware.org/mobile-wheels/) project. Projects build them with [cibuildwheel](https://cibuildwheel.pypa.io/), which supports iOS and Android. Binary wheels can't be added to the app after it's built, so the useful ones are bundled with it.

Where a pure-Python replacement exists, the launcher can use it instead. These **aliases** are listed on the Packages page in Setup:

- **substitute**: install another package in its place. Built in: `pyyaml` → `pyyaml-pure`, which provides the same `yaml` module. By default it's only used when the original has no compatible wheel, and the version pin is ignored, because the two projects number their versions differently.
- **bundled**: already provided by the app. Built in: `toga` → the bundled `toga-core`.

You can add your own in `launcher.toml`, or for one script or project in `[tool.stub_launcher.aliases]`:

```toml
[tool.stub_launcher.aliases]
somepackage = { kind = "substitute", target = "somepackage-pure", when = "always" }
```

`when` is `"no_wheel"` (the default) or `"always"`; `specifier` is `"drop"` (the default) or `"keep"`.

## Hardware

Prototypes can use your **location**, **camera**, **photo library** (to save images) and **local network**. The system asks for permission the first time a prototype uses each one, and you can change your answer later in the system's app settings. The Examples' `hardware/` folder has a script for each.

**Changed your mind about a permission?** The system only asks once. To change your answer, tap *Open Settings* in the Setup tab (its Permissions section shows what's allowed), or go to the Settings app → MyPyStub (on Android, the app's permissions page in system settings). A permission only appears there after a prototype has asked for it. The hardware examples offer to open Settings when a permission was declined.

## Help

This help page! You are here.

## Credits

Icons: [Uicons by Flaticon](https://www.flaticon.com/uicons).
