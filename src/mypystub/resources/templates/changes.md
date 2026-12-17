# What's New

## 2026.12.17.1 (2026-12-17)

### New

- Bank Tracker joins the Claude examples: track bank balances, tiered interest and transfers between your accounts.
- FuelWatch WA joins the examples under Contrib → Gemini: compare WA fuel prices after voucher discounts. The Claude examples now live under Contrib → Claude.
- GitHub Releases now include the mobile wheels MyPyStub is built with, so your own Briefcase app can install them.
- Android: Setup has a Theme choice. Keep Toga's Material 3 light or dark as the system is, or make it always light or always dark. It applies straight away.
- t-arn has contributed FileBrowser as a demonstration of his taTogaLib to support the app. Thank you!

### Fixed

- On Android, the Documents link inside the app's data folder is gone: it confused people and sent Android 16's Files app round in a circle. Setup has a new switch, Show all folders in Files, to show the app's older files there instead (off by default).
- On Android, Show all folders in Files no longer shows the wrong folder, or a folder Files can't read, when Files was already open. The switch now says a restart is needed: close Files and MyPyStub after changing it.
- On Android, the README from older versions moves into the Documents folder as README.txt, so it shows in the Files app and the List. An empty Documents folder gets one too, so Files shows it on iPhone and iPad.
- Plain-text files such as README.txt now wrap to the screen width instead of running off the side.

## 2026.12.11.2 (2026-12-11)

### New

- A script whose screen fails to build now ends its run with ❌ and the error, instead of staying "running". If a script is still running for another reason, running another asks whether to stop waiting for it, so you no longer have to end the app.
- I now provide cryptography and lxml wheels to both iOS and Android on the latest Python version as part of trying to stay up-to-date.
- MyPyStub now has a native Mac version in TestFlight, offered beside the iPad version in the same app.

### Fixed

- On Android, a long press on a list row shows Info and Setup again without also running the row.
- Blog Master and Media Hub can be left again: with Back on iPhone, iPad and Android, and with Exit on Setup on a Mac. The other examples that take over the screen now use the system Back too, instead of a Back button of their own.
- Web apps made of a folder, such as the tip calculator, show again when MyPyStub runs on a Mac. Before, the page stayed blank.
- On iPad, the launcher's tabs now reach the bottom of the screen instead of leaving a gap the height of the tab bar.
- The Mac App Store build of MyPyStub has no Native mode switch: its sandbox stops it running a separate Python, so it installs and runs prototypes the way the iPad version does.

## 2026.12.8.1 (2026-12-08)

### New

- Updated to Toga 0.6.0 final - Android gets a new look, and various APIs are deprecated.

## 2026.12.4.1 (2026-12-04)

### New

- New › From AI: choose the skill to follow (a script or web page, or a Briefcase project), and **Share skill** gives it as a file to an assistant that takes files. The skills are also in a **Skills** folder in the Files app.
- MyPyStub follows dark mode better. On Android, Help, About and the other in-app pages switch to dark colours, and on Android and macOS the list icons stay visible on a dark background.
- On iPhone and iPad, a Back button now appears at the top left whenever there is somewhere to go back to, as Android's Back does: up a folder, out of a screen, or to the tab you were on before. On both, screens no longer show a second Back button of their own, which leaves more room.
- Share files and folders to MyPyStub from another app on iOS. They show the same preview as Paste, and Import adds them to the top of Documents.
- **New** now makes folders too: choose **Folder** beside Script and Project, so the separate New Folder button is gone. Where nothing can be added, such as in Examples, the New and Paste row is hidden instead of greyed out, giving the list more room.
- A folder's README now shows as a row just below **..**, so it's easy to spot. Tap it to read it.
- Each folder in **Examples** now has its own README describing what's in it.

### Fixed

- On iPhone and iPad, **Open Documents in Files** opens the app's folder again, instead of only switching to Files.
- On iOS, content now stays clear of the notch and Dynamic Island after turning the phone to landscape, without relying on a hidden helper window. The Help tab no longer leaves a blank gap under its pages for the share buttons, which now appear side by side only on the About page.
- A script that starts its own Toga app (as a Briefcase app's main file does) now ends with a clear "Can't Run" message, instead of breaking every dialog afterwards.

## 2026.12.1.2 (2026-12-01)

### New

- Builds Android with a locally built Chaquopy to get newer Python patch releases temporarily.
- On Android 13 and later, Back now shows the right predictive back animation: a peek at the previous screen inside the app, or at the home screen when Back would leave it. New projects get the same.

## 2026.11.30.1 (2026-11-30)

### New

- The Documents category now shows the app's data folder on every platform. On Android and macOS a Documents folder inside it links to the folder your files were in before, so they stay listed without being moved. Open Documents in Files opens the folder in Finder on a Mac. The log is in the app's logs folder.
- New has a From AI option: it copies a prompt, for an AI assistant, that points at the MyPyStub script skill and includes what you want. Paste the reply with Paste.
- New › From AI: the request box fills the screen, the request is optional (the assistant then asks), and **Put the skill in the prompt** includes the skill itself for an assistant that can't read the web.

### Fixed

- If the app can't start, it now shows what went wrong instead of closing. Android's launch screen now shows the app's icon, as iOS's does.
- Saved state that can't be used no longer stops start-up: an unusable resume file is deleted, and a launcher.toml that doesn't parse is moved aside and the defaults are used.
- On Android, New › Script no longer fails with "No such file or directory", and New › Project makes a complete project, with its Python files and its .gitignore.
- On iOS, the list on the List tab no longer sits a bar's height below its buttons.
- A single web page opens directly, and its JavaScript console (output, warnings and errors, with where they happened) shows in the Script tab, or the Experimental Console. A web page with a space in its name opens, and a script and a page with the same name no longer show it twice ("Game (Game)").

## 2026.11.26.1 (2026-11-26)

### New

- A folder has a Setup page like a category's: the environment variables and working folder set there apply to every script inside it, and inherited values carry the inherited icon.
- Projects made with **New** use MyPyStub's own Script view when run on their own, so their output, errors and questions look and behave as they do in MyPyStub.
- New projects come with instructions for coding agents (AGENTS.md) and a skill describing how to build an app that runs both in MyPyStub and on its own. A second skill helps a chatbot write a complete single-file script to paste into MyPyStub.
- The Logs tab has a Share button (⇪) that sends a copy of the log as a text file, for bug reports. Share now works on a Mac too (its share menu), and shows the file in its folder on other computers.

### Fixed

- On macOS, right-clicking a row in the List shows Info and Setup without also running the script or opening the folder, so Setup and Info act on the row you clicked, including `..` and the categories.
- On a small iPhone in landscape, an input() or getpass() question now sits beside its field so both stay visible above the keyboard, and the Script tab no longer keeps growing behind the keyboard.

## 2026.11.22.1 (2026-11-22)

### New

- A script's description on its Info page is now shown as Markdown (lists, `code`, links and emphasis), with the same safety as READMEs.
- Setup's **Backup** no longer freezes the app, and backs up only your Documents and settings (not installed packages or other downloads). A new **Restore** button beside it puts a backup back, keeping anything it replaces. Setup's buttons can now show icons.
- Setup's Environment list now fills the screen, inherited variables can be marked with an icon, and they're shown straight away when there are none of your own. Setup › Packages folds its list of user packages, like the other sections.
- With the Experimental Console, the window's title starts with ⏳ while a script runs and ⌨️ while it waits for you to type, and the keyboard comes up once when it starts waiting. The status row steps aside while you type.
- Each script's Setup has a **Working folder**: its own folder, a folder in the cache, or one in Documents. Swipe right on Examples or Documents to set it for everything in them. Examples now run in the cache by default, so examples that write files (such as `fancy.py`) work.
- Check for updates shows a progress bar counting through the packages it asks about, and installing a script's or project's dependencies, or Update all, counts through the downloads and installs.
- New examples: Snake Game, a classic snake game drawn on a canvas with arrow buttons, pause and a speed-up as you score; and paste_to_html, which saves the text you've copied as an HTML file.
- Check for updates now notices when Toga or toga-console, which the app takes from their git repositories, have newer commits, with a link to what changed. Before, toga-console was never checked and Toga was compared with its last PyPI release.
- Check for updates remembers its answers for the day, so checking again soon is quick and asks only about what's changed, and the Packages page shows the last results and when they were found. The wording no longer mentions TestFlight, as Android builds come from elsewhere.
- Packages you install from a git repository (name @ git+https://…) now remember the commit they came from, so Check for updates tells you when their branch has newer commits, and Update all brings them up to date.
- The result of Check for updates is a short line with emoji that fits a small phone, such as 📦 ✅ up to date · 📱 ⚠️ 4 behind, instead of running off the edge. Setup's progress row lines up its spinner, text and bar. An empty section's switch is greyed out. Arguments show just the argument, and inherited environment variables show just their value, with where they come from under ⓘ.
- Paste now works out what the text you copied is: a web page is saved as .html, Markdown as .md, JSON as .json, a notebook as .ipynb, and Python as .py as before, instead of always as a Python script. When it can't tell, it asks: end the name in .py, .html, .md or another ending to choose, or it is saved as .txt.
- Packages that PyPI offers only as source (no wheel) are now built on the device when a prototype needs them, if they are pure Python, as well as installed from wheels.

### Fixed

- Starting a script while another is still running (waiting for input, or with its own screen still up) now says "Another script is already running" and shows the Script tab, instead of running both at once and mixing up their input and output.
- Scripts that write bytes to `sys.stdout.buffer` or `sys.stderr.buffer`, read bytes from `sys.stdin.buffer` (Experimental Console), or call `sys.stdout.reconfigure()` now work in the app as they do at a terminal.
- On iPad, the tabs use the system's own tab bar again, with nothing hidden under it: List's New, New Folder and Paste row shows, and Logs and Setup no longer open blank.
- The app's own diagnostics (SafeArea's layout readings, package installs, launches and so on) no longer appear among a running script's output: everything the app logs goes to the Logs tab only. A script's own logging goes there too unless the script sets logging up itself.
- Source dependencies (a git or archive URL) install on iPhone and iPad again; building them failed on iOS with "module 'os' has no attribute 'system'".

## 2026.11.19.1 (2026-11-19)

### New

- A dependency given as a source URL (a GitHub repository or an archive) is now built with its own build backend, so projects with dynamic versions, Poetry or setup.py metadata install too.
- **New** on the List tab starts a script or a full project. A project is a Briefcase app that also builds on a computer for iOS, Android and desktop as it is; on its own it shows its output, keeps a log, and offers Restart if it stops. The Setup tab's New Project field is gone. On Android, MyPyStub's documents now appear in the Files app under a new root: if Files had MyPyStub pinned or in its recent places, that entry may stop working until you open MyPyStub from the Files app's list again. Links to individual files keep working.
- On Android, Share (scripts, projects and zipapps), Backup, About's Share and Share source code now open Android's share sheet.
- On desktop, Native mode (a Setup switch, on by default) installs dependencies with pip into one managed venv and runs each prototype in its own Python process, so it behaves as it would with the real tools. Its output, errors and input still use the Script tab.
- Dependencies can name a repository on GitHub, GitLab or Bitbucket with pip's form (`name @ git+https://github.com/owner/repo@tag`), which installs the same way on a phone (as an archive) and with pip on a computer. A repository's web page address is no longer accepted, since pip can't install it; the message gives the form to use.
- An **Experimental Console** switch in Setup (off by default) shows the Script tab in toga-console, BeeWare's console widget, from the next run: output and errors in one view, and `input()` typed straight into it.
- On iPhone, the launcher keeps its tabs and screens clear of the keyboard, including in landscape, and of the notch and home indicator.
- Setup's Environment screen no longer repeats an intro line and a foldable heading; it opens straight to the variables.
- On Android, the on-screen keyboard no longer covers the bottom of the Script tab and other screens.

### Fixed

- The contributed examples (blog_master and media_hub) now start on Android: pasting text and images uses Android's clipboard, sharing a media_hub page uses Android's share sheet, and features that are iOS-only say so instead of failing.
- The Script tab now says how a run ended, with ✅ or ❌: an error or a non-zero exit status stays on show after its message, instead of turning back into Finished.
- On Android, the keyboard now closes once a script stops asking for input, instead of staying up over the Script tab.

## 2026.11.18.1 (2026-11-18)

### Fixed

- Scripts on iOS run again. Since 2026.11.13.1 they seemed to hang with no output, only moving on when you switched tabs.
- On Android, the screen no longer stays blank when you reopen the app after Back closed it.

## 2026.11.17.2 (2026-11-17)

### New

- Paste now works on Android for copied text: it previews the text as a script and asks for a name. Copied files aren't supported yet.
- A web app's Info page shows its HTML, and the stylesheets and scripts beside it, highlighted with line numbers and folded after 300 lines, like a script's source.
- Rows in the list are named from the item's own metadata where it has one (a project's display or Briefcase app name, a zipapp's package name, a web app's name), and the window is titled with the last script's name on the Script tab and Launcher elsewhere.
- We now support building for Android with alternative Python versions. I have extended the Python packages that are included as a result to include those that _chaquopy_, which is automatically trusted by _briefcase_, offers mainly for older Python versions.
- On Android, the Back gesture and button now work in the app: they close the screen you are on (as its own Back, Cancel or Done would), return to the List tab, and go up a folder at a time, before leaving the app.
- Android releases now attach a Python 3.13 build of MyPyStub to the GitHub Release, which installs beside the main app.

### Fixed

- On Windows and Linux the list's icons are loaded as icons, so the list no longer fails with an error about a missing path.
- On the Script and Logs tabs the text fills the screen again after rotating or hiding the errors pane, and screens are laid out again when the window changes size.
- On Android, a long press on a row now opens Info and Setup without also running the script.
