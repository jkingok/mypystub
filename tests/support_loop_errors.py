"""Send the test app's loop errors through hooks.report_exception, as MyPyStub does.

MyPyStub's own start-up installs a loop exception handler that reports through
:func:`mypystub.hooks.report_exception`; the shared dummy app has none.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
import toga

from mypystub import hooks


@pytest.fixture(name="loop_errors_reported")
def loop_errors_reported_fixture(app: toga.App) -> Iterator[None]:
    """Report the loop's uncaught exceptions as the launcher does."""

    def handler(_loop: Any, context: dict[str, Any]) -> None:
        if (error := context.get("exception")) is not None:
            hooks.report_exception(type(error), error, error.__traceback__)

    previous = app.loop.get_exception_handler()
    app.loop.set_exception_handler(handler)
    yield
    app.loop.set_exception_handler(previous)
