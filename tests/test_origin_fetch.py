"""Finding and downloading versions, from a pretend internet."""

import hashlib
import json
from pathlib import Path

import httpx2
import pytest

from mypystub import origin_fetch as f
from mypystub import origins as o
from tests.support_origins import NEW, OLD, Internet, zipped


def get(net: Internet, typed: str, scratch: Path) -> tuple[f.Release, Path]:
    target = o.parse(typed)
    with net.client() as client:
        release = f.newest(client, target, scratch)
        assert release is not None
        return release, f.fetch(client, target, release, scratch)


def test_a_repository_is_fetched_at_its_commit(tmp_path: Path) -> None:
    net = Internet()
    release, path = get(net, "https://github.com/o/tool", tmp_path)
    assert release.version == OLD
    assert (path / "main.py").read_text() == "print('one')\n"
    origin = o.Origin("git", "git+https://github.com/o/tool", "tool", OLD)
    with net.client() as client:
        assert f.newer(client, origin, tmp_path) is None
        net.move_on(main_py="2")
        found = f.newer(client, origin, tmp_path)
    assert found is not None and found.version == NEW


def test_a_folder_of_a_repository(tmp_path: Path) -> None:
    net = Internet()
    net.files = {"apps/one/main.py": "1", "apps/two/main.py": "2"}
    url = "git+https://github.com/o/tool#subdirectory="
    _, path = get(net, f"{url}apps/two", tmp_path / "a")
    assert path.name == "two" and (path / "main.py").read_text() == "2"
    for number, bad in enumerate(("nope", "../..")):
        with pytest.raises(o.OriginProblem, match="no folder"):
            get(net, url + bad, tmp_path / str(number))


def test_a_file_is_asked_for_only_if_changed(tmp_path: Path) -> None:
    net = Internet()
    url = "https://x.org/a.py"
    net.pages[url] = httpx2.Response(200, content=b"1", headers={"etag": '"e"'})
    release, path = get(net, url, tmp_path)
    assert path.read_bytes() == b"1"
    origin = o.Origin("file", url, "a", release.version, release.etag)
    with net.client() as client:
        assert f.newer(client, origin, tmp_path) is None  # same content
        assert net.asked[-1].headers["if-none-match"] == '"e"'
        net.pages[url] = httpx2.Response(304)
        assert f.newer(client, origin, tmp_path) is None
        net.pages[url] = httpx2.Response(200, content=b"2")
        assert f.newer(client, origin, tmp_path) is not None


def pypi(net: Internet, sha256: str | None = None, sdist: bool = True) -> None:
    data = zipped({"pkg-1.0/pyproject.toml": "[project]"})
    entry = {
        "packagetype": "sdist" if sdist else "bdist_wheel",
        "filename": "pkg-1.0.zip",
        "url": "https://files.pythonhosted.org/pkg-1.0.zip",
        "digests": {"sha256": sha256 or hashlib.sha256(data).hexdigest()},
    }
    answer = json.dumps({"info": {"version": "1.0"}, "urls": [entry]})
    net.pages["https://pypi.org/pypi/pkg/json"] = httpx2.Response(200, text=answer)
    net.pages[entry["url"]] = httpx2.Response(200, content=data)


def test_a_package_comes_as_its_source(tmp_path: Path) -> None:
    net = Internet()
    pypi(net)
    release, path = get(net, "pkg", tmp_path)
    assert release.version == "1.0" and (path / "pyproject.toml").is_file()
    pypi(net, sha256="0" * 64)
    with pytest.raises(o.OriginProblem, match="damaged"):
        get(net, "pkg", tmp_path / "b")
    pypi(net, sdist=False)
    with pytest.raises(o.OriginProblem, match="no source"):
        get(net, "pkg", tmp_path / "c")


def test_problems_are_explained(tmp_path: Path) -> None:
    net = Internet()
    with pytest.raises(o.OriginProblem, match="Private"):
        get(net, "https://github.com/o/private", tmp_path)
    with pytest.raises(o.OriginProblem, match="nothing public"):
        get(net, "https://x.org/a.py", tmp_path)
    net.pages["https://x.org/a.py"] = httpx2.Response(403)
    with pytest.raises(o.OriginProblem, match="an hour"):
        get(net, "https://x.org/a.py", tmp_path)
    net.pages["https://x.org/a.zip"] = httpx2.Response(200, content=b"not a zip")
    with pytest.raises(o.OriginProblem, match="unpacked"):
        get(net, "https://x.org/a.zip", tmp_path)
    net.pages["https://x.org/b.zip"] = httpx2.Response(
        200, content=zipped({"../evil.py": "1"})
    )
    with pytest.raises(o.OriginProblem, match="unsafe"):
        get(net, "https://x.org/b.zip", tmp_path / "b")
    net.down = True
    with pytest.raises(o.OriginProblem, match="offline"):
        get(net, "https://github.com/o/tool", tmp_path)


def test_a_download_can_not_leave_https(tmp_path: Path) -> None:
    net = Internet()
    net.pages["https://x.org/a.py"] = httpx2.Response(
        302, headers={"location": "http://x.org/a.py"}
    )
    net.pages["http://x.org/a.py"] = httpx2.Response(200, content=b"1")
    with pytest.raises(o.OriginProblem, match="https"):
        get(net, "https://x.org/a.py", tmp_path)
