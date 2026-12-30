"""Ask for and download versions of what :mod:`origins` follows.

Everything is anonymous, over https. A check is one small request: the newest
commit of a branch, a package's newest release, or a file "if it has changed"
(an ETag). Works on the caller's thread, so the launcher calls it off the loop.

Kept free of Toga imports so it can be unit tested on desktop.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from urllib.parse import urldefrag, urlsplit

import httpx2

from . import git_updates, paste_import
from .direct_refs import url_filename
from .git_hosts import archive_url
from .maintenance import MaintenanceError, fetch_json
from .origins import Origin, OriginProblem, Target

DOWNLOAD_LIMIT = 200 * 1024 * 1024  # bytes
PYPI_URL = "https://pypi.org/pypi/{}/json"


@dataclass(frozen=True)
class Release:
    """One version that can be installed."""

    version: str
    url: str  # what to download
    sha256: str = ""  # what it must hash to, where that is known
    etag: str = ""
    path: Path | None = None  # already downloaded: checking a file fetches it


def _explained(target: Target, error: MaintenanceError) -> OriginProblem:
    """`error` in terms of what the user typed."""
    cause = error.__cause__
    code, host = 0, "The site"
    if isinstance(cause, httpx2.HTTPStatusError):
        code, host = cause.response.status_code, cause.request.url.host
    if code in (401, 404, 422) and target.kind == "git":
        return OriginProblem(
            "There's no public repository, branch or tag there. Private "
            "repositories aren't supported yet. For a folder inside a "
            "repository, end the URL with #subdirectory=its/path."
        )
    if code in (401, 404):
        return OriginProblem("There's nothing public at that address.")
    if code in (403, 429):
        return OriginProblem(
            f"{host} refused the request. It may be limiting how often it can "
            "be asked: try again in an hour."
        )
    return OriginProblem(str(error))


def _download(
    client: httpx2.Client, url: str, folder: Path, etag: str = ""
) -> Release | None:
    """Fetch `url` into `folder`; None if it still has `etag`."""
    url = urldefrag(url).url
    target = folder / (url_filename(url) or "download")
    digest, size = hashlib.sha256(), 0
    headers = {"If-None-Match": etag} if etag else {}
    try:
        with client.stream(
            "GET", url, headers=headers, follow_redirects=True
        ) as response:
            if response.status_code == 304:
                return None
            response.raise_for_status()
            if response.url.scheme != "https":
                raise MaintenanceError("The download isn't over https.")
            folder.mkdir(parents=True, exist_ok=True)
            with target.open("wb") as stream:
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > DOWNLOAD_LIMIT:
                        raise MaintenanceError("It's too big to add (over 200 MB).")
                    digest.update(chunk)
                    stream.write(chunk)
            found = digest.hexdigest()
            return Release(found, url, found, response.headers.get("etag", ""), target)
    except httpx2.HTTPError as error:
        raise MaintenanceError(
            f"Couldn't download from {urlsplit(url).netloc}: {error}"
        ) from error


def _git_release(client: httpx2.Client, target: Target) -> Release:
    source = git_updates.requested(target.name, target.url)
    assert source is not None  # origins.parse made sure
    commit = git_updates.latest_commit(client, source)
    if not commit or git_updates.FULL_SHA.fullmatch(commit) is None:
        raise MaintenanceError(f"{source.host} gave an unexpected answer.")
    archive = archive_url(git_updates.at_commit(target.url, commit))
    assert archive is not None
    return Release(commit, urldefrag(archive).url)


def _pypi_release(client: httpx2.Client, target: Target) -> Release:
    data = fetch_json(client, PYPI_URL.format(target.url.replace("==", "/")), "PyPI")
    try:
        version = str(data["info"]["version"])
        sources = [f for f in data["urls"] if f["packagetype"] == "sdist"]
        usable = [f for f in sources if paste_import.is_archive(f["filename"])]
        if not usable:
            raise OriginProblem(
                f"PyPI has no source for {target.name} {version}, only files to "
                "install, so there's no project to add."
            )
        return Release(version, usable[0]["url"], usable[0]["digests"]["sha256"])
    except (KeyError, TypeError) as error:
        raise MaintenanceError(f"Unexpected answer from PyPI: {error}") from error


def newest(
    client: httpx2.Client, target: Target, scratch: Path, etag: str = ""
) -> Release | None:
    """The newest version of `target`; None if a file still has `etag`.

    Raises OriginProblem, with a message for the user.
    """
    try:
        match target.kind:
            case "git":
                return _git_release(client, target)
            case "pypi":
                return _pypi_release(client, target)
            case _:
                return _download(client, target.url, scratch, etag)
    except MaintenanceError as error:
        raise _explained(target, error) from error


def newer(client: httpx2.Client, origin: Origin, scratch: Path) -> Release | None:
    """A version of `origin` other than the one here, or None."""
    if origin.target.pinned:
        return None
    release = newest(client, origin.target, scratch, origin.etag)
    return None if release is None or release.version == origin.version else release


def fetch(
    client: httpx2.Client, target: Target, release: Release, scratch: Path
) -> Path:
    """Download `release` into `scratch`, and unpack it if it's an archive.

    Returns the file or folder to add. A repository's ``#subdirectory=`` is the
    folder. Raises OriginProblem, with a message for the user.
    """
    if release.path is None:
        try:
            found = _download(client, release.url, scratch)
        except MaintenanceError as error:
            raise _explained(target, error) from error
        assert found is not None and found.path is not None
        if release.sha256 and found.sha256 != release.sha256:
            raise OriginProblem("The download is damaged: its hash doesn't match.")
        path = found.path
    else:
        path = release.path
    if not paste_import.is_archive(path.name):
        return path
    unpacked = scratch / "unpacked"
    unpacked.mkdir()
    try:
        folder = paste_import.extract_archive(path, unpacked)
    except paste_import.ARCHIVE_ERRORS as error:
        raise OriginProblem(f"The archive can't be unpacked: {error}") from error
    source = (
        git_updates.requested(target.name, target.url) if target.kind == "git" else None
    )
    if source is not None and source.subdirectory:
        inside = folder / PurePosixPath(source.subdirectory)
        if not inside.resolve().is_relative_to(folder.resolve()) or not inside.is_dir():
            raise OriginProblem(f"There's no folder {source.subdirectory} in it.")
        return inside
    return folder
