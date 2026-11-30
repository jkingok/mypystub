"""A web app whose page has a space in its name is served (#372)."""

from pathlib import Path
from urllib.request import urlopen

from mypystub import webapps


def test_a_page_with_a_space_is_found(tmp_path: Path) -> None:
    (tmp_path / "Klondike Solitaire.html").write_text("<p>cards</p>")
    server = webapps.StaticServer(tmp_path, "Klondike Solitaire.html")
    url = server.start()
    try:
        assert url.endswith("/Klondike%20Solitaire.html")
        assert urlopen(url).read() == b"<p>cards</p>"
    finally:
        server.stop()
