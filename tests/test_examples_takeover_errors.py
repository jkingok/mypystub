"""A takeover example whose screen fails to build fails its run.

The bundled takeover examples build their screen on the app's loop after
main() has returned, and push the launcher's screen only once theirs is built.
A build error leaves the launcher as it was and ends the run with ❌.
"""

from pathlib import Path

import pytest
import toga

from mypystub import ui
from tests.support_loop_errors import loop_errors_reported_fixture  # noqa: F401
from tests.support_ui import tap, wait_for

EXAMPLE = (
    Path(ui.__file__).parent
    / "resources"
    / "examples"
    / "contrib"
    / "claude"
    / "mpg to l100km.py"
)


@pytest.mark.usefixtures("loop_errors_reported")
def test_a_failed_screen_fails_the_run(
    proto: ui.Prototype,
    app: toga.App,
    docs: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    window = app.main_window
    assert isinstance(window, toga.MainWindow)
    broken = EXAMPLE.read_text().replace("margin_top=10", "no_such_property=10")
    (docs / "broken.py").write_text(broken)
    proto.reload_menu(proto.script_list)
    before = window.content
    depth = len(proto.content_stack())
    tap(proto, "broken", monkeypatch, app)
    wait_for(app, lambda: not proto.running)
    assert proto.script_activity.text.text == "❌ Failed: TypeError"
    assert "no_such_property" in proto.error_text.value
    assert window.content is before  # the launcher's screen, untouched
    assert len(proto.content_stack()) == depth
