"""The web app server's MIME types load where a system file can't be read.

The iOS app on a Mac sees /etc/apache2/mime.types but its sandbox can't read
it, and ``mimetypes.init()`` doesn't catch that, so every request failed.
"""

import mimetypes
from pathlib import Path
from typing import Any

import pytest

from mypystub import webapps


def test_unreadable_system_files_are_left_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    blocked = tmp_path / "mime.types"
    blocked.write_text("application/x-blocked blocked\n")
    usable = tmp_path / "usable.types"
    usable.write_text("application/x-usable usable\n")
    monkeypatch.setattr(mimetypes, "knownfiles", [str(blocked), str(usable)])
    monkeypatch.setattr(mimetypes, "inited", False)
    real_open = open

    def sandboxed_open(name: object, *args: Any, **kwargs: Any) -> Any:
        if str(name) == str(blocked):
            raise PermissionError(1, "Operation not permitted", str(name))
        return real_open(name, *args, **kwargs)

    monkeypatch.setattr("builtins.open", sandboxed_open)
    try:
        webapps.init_mimetypes()
        assert mimetypes.guess_type("app.js")[0] == "text/javascript"
        assert mimetypes.guess_type("a.usable")[0] == "application/x-usable"
        assert mimetypes.guess_type("a.blocked")[0] is None
        assert mimetypes.knownfiles == [str(usable)]
    finally:
        monkeypatch.undo()
        mimetypes.init()  # as it was, for the other tests


def test_once_loaded_it_does_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    mimetypes.init()
    monkeypatch.setattr(mimetypes, "init", lambda files=None: pytest.fail("again"))
    webapps.init_mimetypes()


def test_the_server_loads_them_before_it_serves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    called: list[bool] = []
    monkeypatch.setattr(webapps, "init_mimetypes", lambda: called.append(True))
    (tmp_path / "index.html").write_text("<p>hi</p>")
    server = webapps.StaticServer(tmp_path)
    server.stop()
    assert called == [True]
