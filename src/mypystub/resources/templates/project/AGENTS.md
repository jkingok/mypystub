# App Template: notes for coding agents

This is a Toga app made from MyPyStub's project template. It runs inside the
MyPyStub launcher on iOS and Android, and on its own as a Briefcase app. Keep
both working. The full rules are in the skill,
`.claude/skills/mypystub-app/SKILL.md`; read it before changing anything.

Prefer `togax_jkingok` (Back, SafeArea, the clipboard, sharing and more; the
skill lists it) to native code or your own version. Back on iOS and Android is
the platform's, through `togax_jkingok.back`, not a button on the screen.

## Yours to edit

- `src/app_template/app.py`: the app; `main()` is its entry point. Add modules
  beside it as it grows.
- `tests/`, `README.md`, `assets/src_icon.png`.
- `pyproject.toml`, in part: `[project]` (packages go in its `dependencies`,
  never in a `requires`), `[dependency-groups]` and the `permission` lines.
  Leave the `requires` lists, names, bundle and platform settings alone. The
  skill's "`pyproject.toml` and Briefcase" says how to do each change.

## Not yours to edit

Shared with MyPyStub and replaced when the project is updated:
`src/app_template/bootstrap.py`, `__main__.py`, `hooks.py`, `script_tab.py`,
`run_status.py`, `logfile.py`, `android/java/`,
`generate_icons.py`, `tests/app_template.py` and `.claude/skills/`. Never edit
`build/`: Briefcase generates it.

## Commands

- `briefcase dev`: run it on this computer.
- `uv run pytest`: the tests. `uv run ruff check . && uv run ruff format .`
- `uv run generate_icons.py` once, then `briefcase build iOS` / `android`.
