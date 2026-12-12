# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "toga",
# ]
# ///
# Unit converter: miles per US gallon <-> litres per 100 km.
#
# Runs inside the MyPyStub app. It stacks its layout onto the existing main
# window, using the same content_stack as the launcher; the run lasts until
# the Back button takes it off again.
import toga
from toga.style import Pack

# Back where the platform puts it: the ‹ in the iOS navigation bar, or Android's
# Back gesture. It comes from togax_jkingok if that's installed (MyPyStub bundles
# it). Without it, or on a desktop, the screens show their own Back buttons.
try:
    from togax_jkingok import back as platform_back
except ImportError:
    platform_back = None
SYSTEM_BACK = platform_back is not None and platform_back.system_back()


def take_platform_back(app, entry, go_back):
    """Have the platform's Back call go_back() while `entry` is on the stack.

    `entry` is what was pushed onto the window's content_stack. Returns the
    function that hands Back back to the launcher; call it once popped.
    """
    back = platform_back
    if back is None or not SYSTEM_BACK:
        return lambda: None

    def ours():
        return any(e is entry for e in getattr(app.main_window, "content_stack", []))

    remove = back.add_handler(app, ours, lambda: go_back() or True)
    back.update()

    def release():
        remove()
        back.update()

    return release


# US gallon: 1 mile = 1609.344 m, 1 US gallon = 3.785411784 L
# L/100km = 235.215 / mpg
MPG_TO_L100 = 235.215


def mpg_to_l100km(mpg):
    if mpg <= 0:
        raise ValueError("mpg must be greater than zero")
    return MPG_TO_L100 / mpg


def l100km_to_mpg(l100):
    if l100 <= 0:
        raise ValueError("L/100km must be greater than zero")
    return MPG_TO_L100 / l100


def build_layout(on_back):
    """Return the converter widget tree. on_back is called by the Back button."""
    mpg_input = toga.TextInput(placeholder="mpg", style=Pack(flex=1))
    l100_input = toga.TextInput(placeholder="L/100km", style=Pack(flex=1))
    result = toga.Label("Enter a value in either field", style=Pack(margin_top=10))

    # Guard so that setting one field from the other does not loop.
    updating = {"busy": False}

    def on_mpg_change(widget):
        if updating["busy"]:
            return
        updating["busy"] = True
        try:
            value = float(mpg_input.value)
            l100 = mpg_to_l100km(value)
            l100_input.value = f"{l100:.2f}"
            result.text = f"{value:g} mpg = {l100:.2f} L/100km"
        except ValueError:
            result.text = "Enter a positive number"
        finally:
            updating["busy"] = False

    def on_l100_change(widget):
        if updating["busy"]:
            return
        updating["busy"] = True
        try:
            value = float(l100_input.value)
            mpg = l100km_to_mpg(value)
            mpg_input.value = f"{mpg:.2f}"
            result.text = f"{value:g} L/100km = {mpg:.2f} mpg"
        except ValueError:
            result.text = "Enter a positive number"
        finally:
            updating["busy"] = False

    mpg_input.on_change = on_mpg_change
    l100_input.on_change = on_l100_change

    title = toga.Label(
        "Fuel economy converter", style=Pack(font_weight="bold", margin_bottom=10)
    )
    row_mpg = toga.Box(
        children=[toga.Label("mpg", style=Pack(width=80)), mpg_input],
        style=Pack(direction="row", margin=5),
    )
    row_l100 = toga.Box(
        children=[toga.Label("L/100km", style=Pack(width=80)), l100_input],
        style=Pack(direction="row", margin=5),
    )
    back = toga.Button("Back", on_press=lambda w: on_back(), style=Pack(margin_top=20))

    return toga.Box(
        children=[title, row_mpg, row_l100, result, *([] if SYSTEM_BACK else [back])],
        style=Pack(direction="column", margin=20, flex=1),
    )


def startup_into(app):
    """Runs on the app's loop: show the converter in the main window."""
    window = app.main_window
    release = None  # gives the platform's Back up again, once taken

    def leave():
        type(app).unstack_from(app)
        if release is not None:
            release()

    content = build_layout(on_back=leave)
    # Only now that the screen is built, keep the launcher's for Back: a
    # screen that fails to build leaves the launcher as it was
    if not hasattr(window, "content_stack"):
        window.content_stack = []
    window.content_stack.append((window.title, window.content))
    window.title = "MPG Converter"
    window.content = content
    release = take_platform_back(app, window.content_stack[-1], leave)
    if not window.visible:
        window.show()


def standalone_startup(app):
    """Used when there is no host app: this script owns the whole Toga app."""
    app.main_window = toga.MainWindow(title="MPG Converter")
    app.main_window.content = build_layout(on_back=lambda: app.exit())
    app.main_window.show()


def main():
    app = toga.App.app
    if app:
        # Inside MyPyStub: show the screen on the app's loop. The run lasts
        # until Back takes the screen off the window's content stack.
        app.loop.call_soon_threadsafe(startup_into, app)
    else:
        # Running standalone (e.g. on the desktop): start our own Toga App.
        app = toga.App(
            "MPG Converter",
            "com.example.mpgconverter",
            startup=standalone_startup,  # pyright: ignore[reportArgumentType]
        )
        app.main_loop()


# Do NOT call main() at module level. MyPyStub's launcher loads this module
# and then calls main() itself, so a module-level call would run it twice.
# The desktop start-up runs only when the file is executed directly.
if __name__ == "__main__":
    main()
