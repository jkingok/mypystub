# Basics

Small scripts that show how a prototype runs.

- `hello_world.py`: print a greeting.
- `hello_you.py`: ask your name with `input()`.
- `console.py`: Python's own console, for multi-line code such as `def` blocks. Errors appear in the *Errors and warnings* pane; `exit()` leaves the console.
- `repl.py`: a tiny prompt built from `input`, `eval` and `print`. Variables persist between lines; `exit()` ends it.
- `show_args.py`: list the arguments you set in **Setup**.
- `show_env.py`: show the environment variables you name, or all of them. Environment variables set on the **Setup** tab's **Environment** page reach every script.
- `args_and_env.py`: greet each name given as an argument, using `$GREETING` if it's set.
- `resume_counter.py`: a counter that saves itself as it goes, so a run that was cut short (by going back, or by iOS ending the app) carries on from where it stopped next time. It shows how a script can resume, using nothing specific to MyPyStub.
- `with_dependency.py`: needs a package from PyPI, which is installed the first time it runs.
- `hello_project/`: a project folder with its own `pyproject.toml`, a package under `src/`, and a dependency. It appears in the list as one entry, "Hello Project".

Swipe right on a script for **Setup** to give it arguments and environment variables. Swipe left on any row for **Info**.
