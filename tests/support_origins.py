"""A pretend internet for the tests of things followed from a URL."""

from __future__ import annotations

import io
import zipfile

import httpx2

OLD, NEW = "a" * 40, "b" * 40
REPO = "https://github.com/o/tool"


def zipped(files: dict[str, str]) -> bytes:
    """A zip of `files`."""
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for name, text in files.items():
            archive.writestr(name, text)
    return data.getvalue()


class Internet:
    """Answers known URLs; `commit` and `files` are GitHub's o/tool."""

    def __init__(self) -> None:
        self.commit = OLD
        self.files = {"main.py": "print('one')\n", "conf.txt": "x"}
        self.pages: dict[str, httpx2.Response] = {}
        self.asked: list[httpx2.Request] = []
        self.down = False

    def move_on(self, **files: str) -> None:
        """Push a new commit holding `files` (with ``_`` for the dot)."""
        self.commit = NEW
        self.files = {name.replace("_", "."): text for name, text in files.items()}

    def answer(self, request: httpx2.Request) -> httpx2.Response:
        """One response."""
        self.asked.append(request)
        if self.down:
            raise httpx2.ConnectError("offline", request=request)
        url = str(request.url)
        if url.startswith("https://api.github.com/repos/o/tool/commits/"):
            return httpx2.Response(200, text=self.commit)
        if url == f"{REPO}/archive/{self.commit}.zip":
            top = f"tool-{self.commit}"
            files = {f"{top}/{name}": text for name, text in self.files.items()}
            return httpx2.Response(200, content=zipped(files))
        return self.pages.get(url, httpx2.Response(404))

    def client(self) -> httpx2.Client:
        """A client that reaches only this."""
        return httpx2.Client(transport=httpx2.MockTransport(self.answer))
