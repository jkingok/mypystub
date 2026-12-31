# What's New

## 2026.12.31.1 (2026-12-31)

### New

- On Android, share files or text to MyPyStub from another app, or choose it in Open with. They show the same preview as Paste, and Import adds them to Documents. On iPhone and iPad too, several files shared together are now previewed one after another.
- Scripts and projects made with **From AI**, and new projects, now go Back the way your device does: the ‹ at the top on iPhone and iPad, and the Back gesture on Android. The AI skills also cover the other ready-made phone features, such as keeping clear of the notch, copying and sharing.
- In the Logs tab, **⧉** copies the whole log to the clipboard.
- When a script has finished, the Script tab offers **⧉** to copy its output and **⇪** to share it as a text file, with the Experimental Console too.
- Setup can limit **Backup versions**: how many to keep of each script or project, and for how long. The newest is always kept, and there is no limit until you choose one.
- **New › From Internet** adds a project or script from a public URL: a GitHub, GitLab or Bitbucket project, a file, or a package on PyPI. Running it later offers a newer version if there is one, keeping your own files and a backup. Pasting a URL, or sharing one as text on Android, works too.
- FuelWatch WA uses the phone's own Back, which closes Brand Discounts first, and its filters fold away under a Filters switch.

### Fixed

- Backup works again on Android when files are dated before 1980, as files unpacked from the app often are. Sharing a project and sharing the app's source had the same problem and are fixed too.
- Tables in a README, and in other Markdown pages, now show as tables. A table wider than the screen scrolls sideways by itself.
- Sharing a .zip to MyPyStub again on iOS adds a new version of its folder, as it does for a script, instead of a second folder ending in -2. iOS's Inbox folder, which only holds what is shared to MyPyStub for a moment, no longer shows in the list.
- FuelWatch WA keeps prices until FuelWatch next updates them, so sorting and changing filters no longer download again. Distance sorting now follows your location, and you can pull the list down to refresh it.
- FuelWatch WA now starts on Android, where it used to fail looking up Perth's time zone.
- The Logs tab's **⤓** goes to the newest line every time. On Android it did nothing after you'd scrolled away, and on iPhone and iPad it sometimes stopped short.
- New projects build and test on a computer again: `briefcase dev`, `briefcase dev --test` and `uv run pytest` all failed in one just made. The AI skill for projects now says exactly what to change in `pyproject.toml`, what to leave alone, and to start from a project made with **New**.
- On iPhone and iPad, a link copied from another app can be pasted as a URL even when no text was copied with it, and opens **New › From Internet**.
- Help no longer includes the outdated note about where Documents is on Android and Mac.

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
