# Takeover

Scripts that replace the launcher's screen with their own.

- `back_button.py`: replace the launcher's screen with your own, then hand it back with a Back button. The simplest takeover, with a button on every platform.
- `takeover_better_back.py`: the same, with Back where the platform puts it: a ‹ in the iOS navigation bar, Android's system Back, or a button on desktop (uses `togax_jkingok.back` if it's installed).
- `nested_takeover.py`: two screens deep, with Back where the platform puts it; each Back goes up one, and the last one returns to the launcher.

## How a takeover works

1. `main()` schedules the screen with `toga.App.app.loop.call_soon_threadsafe(...)` and returns. Don't hold it open with a `threading.Event`.
2. On the main thread, **build your screen first**. Then push the launcher's onto `main_window.content_stack` as `(window.title, window.content)` and show yours. If building fails, the launcher's screen is left as it was.
3. On Back, pop the stack and restore that title and content.
4. For Back where the platform puts it, import `togax_jkingok.back` optionally. Where `back.system_back()` is true (iOS and Android), leave out your own Back buttons, and after showing your screen call `back.add_handler(app, showing, go_back)` and `back.update()`. Back asks the handler added last first, so yours takes it while `showing()` is true. Remove it, and call `back.update()` again, once you've popped. The other bundled takeovers (the Claude examples, the SafeArea probe, Blog Master and Media Hub) do the same.

The run lasts until the launcher's screen is popped. An uncaught error from your code, even on the main thread after `main()` has returned, ends the run as ❌ Failed. Everything here is plain Toga, so the same script runs on its own with `python`.

## Widgets MyPyStub replaces

Your script shares the launcher's Toga. The launcher registers its own versions of these widgets with [`toga.register_impl`](https://github.com/beeware/toga/pull/4905) before it makes any, so your widgets of the same kind get them too:

| Widget | Platform | What's different | Registered by |
|---|---|---|---|
| `OptionContainer` | iOS | A tab is laid out again whenever UIKit gives it a new size, so tabs first shown at 0×0 (iPadOS 26's floating tab bar) aren't blank. When a tab first gets a size, `on_select` is sent again. | `togax_jkingok/_ios_tabs.py` |
| `DetailedList` | macOS | A right-click shows the row's actions without selecting it, so it doesn't also call `on_select` (as Toga's own Android and iOS lists do). Icons the launcher marks are drawn in the row's text colour (yours keep their colours). | `togax_jkingok/_cocoa_detailedlist.py` |
| `App` | Android | Android's Back gesture or button goes to `togax_jkingok.back`, which the launcher (and `takeover_better_back.py`) use to go back a screen. Back with nothing to go back to behaves as usual. What other apps share goes to `togax_jkingok.incoming`, which the launcher previews. | `togax_jkingok/_android_app.py` |
| `MainWindow` | iOS | The window is made for the app's scene, and URLs or files sent to the app are passed on. | `togax_jkingok/_ios_scene_window.py` |
| `MultilineTextInput` | Android | `scroll_to_bottom` and `scroll_to_top` always scroll. Toga's own do nothing if the cursor is already there, even when the text has been dragged away from it. | `mypystub/text_scroll.py` |

Everything else is Toga's own.

## Registering your own

To change one of these, or any other widget, subclass **Toga's** backend class (for example `toga_iOS.widgets.optioncontainer.OptionContainer`, not the launcher's) and decorate it:

```python
import toga
from toga_iOS.widgets.optioncontainer import OptionContainer


@toga.register_impl("OptionContainer")
class MyOptionContainer(OptionContainer): ...
```

Register it before you make the first widget of that kind. Inside MyPyStub, yours replaces the launcher's for widgets made after it. Toga warns that the name was already registered, and the last registration wins. When your run ends, the launcher puts its own registrations back, so yours lasts only for your run, just as `sys.argv` and the environment do.
