"""Things in Documents that came from the internet, and where from.

**New › From Internet** adds a project or script from a URL and remembers the
URL, so a launch can ask whether there is a newer version. What can be typed
(:func:`parse`), all of it public and over https:

- a git repository on GitHub, GitLab or Bitbucket: ``git+https://…[@<ref>]
  [#subdirectory=…]`` as pip takes it, or the address of its web page, or of
  its Download ZIP. Its version is the commit its branch is at;
- one file: a ``.py``, ``.pyz``, ``.html`` or archive at a URL, or such a file's
  page on one of those hosts. Its version is a hash of its content;
- a package on PyPI, by name (``name`` or ``name==1.0``) or its page's address,
  as the source PyPI has. Its version is the release's.

Each is remembered in ``origins.json``, beside ``launcher.toml``, under its path
in Documents (as run settings are). That includes the hash of every file as it
arrived, so an update can tell what was changed here from what was not. See
:func:`merge_local` for what an update does with each file.

Kept free of Toga imports so it can be unit tested on desktop.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import tempfile
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any, Literal
from urllib.parse import urldefrag, urlsplit

from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name

from . import git_updates, versions
from .direct_refs import url_filename
from .git_hosts import host_of, page_suggestion
from .paste_import import archive_stem, is_archive

log = logging.getLogger(__name__)

STORE_NAME = "origins.json"
FILE_SUFFIXES = (".py", ".pyz", ".html", ".htm")
# Made by running or browsing, so neither the author's nor the user's
IGNORED_NAMES = frozenset({"__pycache__", ".DS_Store"})
NAMED_URL = re.compile(r"[A-Za-z0-9._-]+(?:\[[^\]]*\])?\s*@\s*(?=[a-z+]+://)")
GITHUB_ARCHIVE = re.compile(
    r"/(?P<repo>[^/]+/[^/]+)/archive/(?:refs/(?:heads|tags)/)?(?P<ref>.+?)"
    r"(?:\.zip|\.tar\.gz)"
)
# A file's page on each host, and the part of it that gives the file instead
FILE_PAGES = {
    "github.com": ("/blob/", "/raw/"),
    "gitlab.com": ("/-/blob/", "/-/raw/"),
    "bitbucket.org": ("/src/", "/raw/"),
}

Kind = Literal["git", "file", "pypi"]


class OriginProblem(ValueError):
    """Something that can't be added from the internet; the message says why."""


@dataclass(frozen=True)
class Target:
    """What a typed URL or name points at: `url` is the form that is kept."""

    kind: Kind
    url: str
    name: str  # what to call it, without an extension

    @property
    def pinned(self) -> bool:
        """Whether it names one version, which can't have a newer one."""
        if self.kind == "git":
            source = git_updates.requested(self.name, self.url)
            return source is not None and source.pinned
        return self.kind == "pypi" and "==" in self.url


def _usable_file(name: str) -> bool:
    return name.lower().endswith(FILE_SUFFIXES) or is_archive(name)


def _git(url: str) -> Target:
    source = git_updates.requested("project", url)
    if source is None:
        raise OriginProblem(
            "Only public repositories on GitHub, GitLab and Bitbucket can be "
            "added so far."
        )
    name = PurePosixPath(source.subdirectory or source.path[-1]).name
    return Target("git", url, name)


def _pypi(typed: str) -> Target:
    try:
        requirement = Requirement(typed)
    except InvalidRequirement:
        raise OriginProblem(
            f"“{typed}” isn't a URL, or a package name on PyPI."
        ) from None
    name = canonicalize_name(requirement.name)
    pins = [(s.operator, s.version) for s in requirement.specifier]
    if not pins:
        return Target("pypi", name, name)
    if len(pins) > 1 or pins[0][0] != "==" or "*" in pins[0][1]:
        raise OriginProblem(
            "Give a PyPI package as its name alone, to follow its releases, or "
            "with one exact version, such as name==1.0."
        )
    return Target("pypi", f"{name}=={pins[0][1]}", name)


def _web(url: str) -> Target:
    parts = urlsplit(url)
    host = host_of(parts.netloc)
    segments = [s for s in parts.path.split("/") if s]
    if parts.netloc.lower() in ("pypi.org", "www.pypi.org"):
        if len(segments) >= 2 and segments[0] == "project":
            return _pypi("==".join(segments[1:3]))
        raise OriginProblem("Use the address of the package's own page on PyPI.")
    if host == "github.com" and (found := GITHUB_ARCHIVE.fullmatch(parts.path)):
        return _git(f"git+https://github.com/{found['repo']}@{found['ref']}")
    filename = url_filename(url)
    if _usable_file(filename):
        if host is not None:
            page, raw = FILE_PAGES[host]
            url = parts._replace(path=parts.path.replace(page, raw, 1)).geturl()
        stem = archive_stem(filename) if is_archive(filename) else Path(filename).stem
        return Target("file", url, stem)
    if suggestion := page_suggestion(url):
        return _git(suggestion)
    raise OriginProblem(
        "That's a web page, not something to add. Use a repository on GitHub, "
        "GitLab or Bitbucket, a file ending in .py, .pyz, .html, .zip or "
        ".tar.gz, or a package's name on PyPI."
    )


def parse(typed: str) -> Target:
    """What `typed` points at. Raises OriginProblem, saying what's wrong."""
    text = NAMED_URL.sub("", typed.strip(), count=1)
    if not text:
        raise OriginProblem("Enter a URL, or a package's name on PyPI.")
    lowered = text.lower()
    if lowered.startswith(("git+ssh://", "ssh://", "git@")):
        raise OriginProblem(
            "Private repositories and SSH aren't supported yet. Use a public "
            "repository's https address."
        )
    if "://" not in text and "/" in text and "@" not in text.partition("/")[0]:
        text = f"https://{text}"  # as browsers show an address
    try:
        parts = urlsplit(text)
        if parts.username or parts.password:
            # It would be kept, and shown, in the clear
            raise OriginProblem("Leave the user name or token out of the URL.")
    except OriginProblem:
        raise
    except ValueError:
        raise OriginProblem(f"“{text}” isn't a URL.") from None
    match parts.scheme.lower():
        case "git+https":
            return _git(text)
        case "https":
            return _web(text)
        case "":
            return _pypi(text)
    raise OriginProblem("Only https:// and git+https:// addresses can be used.")


# -- What is remembered --------------------------------------------------------


@dataclass(frozen=True)
class Origin:
    """Where one thing in Documents came from, and what arrived."""

    kind: Kind
    url: str
    name: str
    version: str
    etag: str = ""
    check: bool = True  # look for a newer version at launch
    skipped: str = ""  # the version the user said no to
    files: Mapping[str, str] = field(default_factory=dict)  # hash by path

    @property
    def target(self) -> Target:
        """What it points at."""
        return Target(self.kind, self.url, self.name)

    @property
    def short_version(self) -> str:
        """The version, for people: a commit or hash cut to seven characters."""
        return short(self.kind, self.version)


def short(kind: Kind, version: str) -> str:
    """A version as people see it."""
    return version if kind == "pypi" else version[:7]


class Store:
    """``origins.json``: every origin, by path relative to Documents."""

    def __init__(self, path: Path) -> None:
        """Read `path`; a missing or damaged file, or entry, is left out."""
        self.path = path
        self.origins: dict[str, Origin] = {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except OSError:
            return
        except ValueError as error:
            log.warning(f"{path.name} can't be read, so nothing is followed: {error}")
            return
        for key, entry in (data if isinstance(data, dict) else {}).items():
            try:
                self.origins[key] = Origin(**entry)
            except TypeError:
                log.warning(f"Ignoring {key} in {path.name}: it isn't an origin")

    def _save(self) -> None:
        data = {key: asdict(origin) for key, origin in sorted(self.origins.items())}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Written beside it first, so ending the app can't leave half a file
        partial = self.path.with_name(f"{self.path.name}.new")
        partial.write_text(json.dumps(data, indent=1), encoding="utf-8")
        os.replace(partial, self.path)

    def find(self, relative: PurePosixPath) -> tuple[PurePosixPath, Origin] | None:
        """The origin of `relative`, or of the closest folder it is in."""
        for path in (relative, *relative.parents):
            if origin := self.origins.get(path.as_posix()):
                return path, origin
        return None

    def put(self, relative: PurePosixPath, origin: Origin) -> None:
        """Remember `origin` for `relative`."""
        self.origins[relative.as_posix()] = origin
        self._save()

    def change(self, relative: PurePosixPath, **changes: Any) -> None:
        """Change some of what is remembered for `relative`."""
        self.put(relative, replace(self.origins[relative.as_posix()], **changes))

    def forget(self, relative: PurePosixPath) -> None:
        """Stop following `relative`; the thing itself stays."""
        if self.origins.pop(relative.as_posix(), None) is not None:
            self._save()


# -- Installing a version ------------------------------------------------------


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def file_hashes(item: Path) -> dict[str, str]:
    """The hash of each file in the folder `item`, or of the file (as ``""``)."""
    if item.is_file():
        return {"": _digest(item)}
    found = {}
    for path in sorted(item.rglob("*")):
        relative = path.relative_to(item)
        if path.is_file() and not IGNORED_NAMES.intersection(relative.parts):
            found[relative.as_posix()] = _digest(path)
    return found


@dataclass(frozen=True)
class Plan:
    """What an update does with the files that aren't as they arrived."""

    kept: list[str]  # changed or added here, and not touched by the new version
    replaced: list[str]  # changed here and in the new version, which wins


def plan_update(
    here: Mapping[str, str], arrived: Mapping[str, str], new: Mapping[str, str]
) -> Plan:
    """Sort the files of `here` that differ from what `arrived`, given `new`."""
    kept, replaced = [], []
    folders = {p.as_posix() for name in new for p in PurePosixPath(name).parents}
    for name, digest in here.items():
        was, will_be = arrived.get(name), new.get(name)
        if digest in (was, will_be):
            continue
        parents = {p.as_posix() for p in PurePosixPath(name).parents}
        if name in folders or parents & new.keys():
            replaced.append(name)  # a file where the new version has a folder
        elif will_be is None or will_be == was:
            kept.append(name)
        else:
            replaced.append(name)
    return Plan(kept, replaced)


def merge_local(item: Path, new: Path, arrived: Mapping[str, str]) -> Plan:
    """Copy into the folder `new` what `item` has that an update should keep.

    A file still as it `arrived` follows the new version: changed, or gone. One
    changed or made here (a script's saved data, say) stays, unless the new
    version changes that same file: then the new one is used, and the old one
    is only in the backup.
    """
    plan = plan_update(file_hashes(item), arrived, file_hashes(new))
    for name in plan.kept:
        target = new / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item / name, target)
    return plan


def install(
    item: Path,
    new: Path,
    arrived: Mapping[str, str] | None = None,
    now: datetime | None = None,
) -> Path | None:
    """Put `new` where `item` is; return the backup of what was there, if any.

    `arrived` (an update) keeps the user's own files, see :func:`merge_local`.
    Without it everything is replaced, as Paste does. `new` is moved.
    """
    with tempfile.TemporaryDirectory(dir=item.parent, prefix=".stage_") as folder:
        # On Documents' own disk before anything there is touched, so what is
        # left is renames, which can be undone
        staged = Path(folder) / "new"
        shutil.move(str(new), str(staged))
        if not item.exists():
            staged.rename(item)
            return None
        if arrived is not None and item.is_dir() and staged.is_dir():
            merge_local(item, staged, arrived)
        previous = versions.back_up(item, now or datetime.now())
        old = Path(folder) / "old"
        item.rename(old)
        try:
            staged.rename(item)
        except OSError:
            old.rename(item)
            raise
        return previous


def display_url(url: str, limit: int = 44) -> str:
    """`url` short enough for one line on a phone."""
    text = urldefrag(url).url.removeprefix("git+").removeprefix("https://")
    return text if len(text) <= limit else f"{text[: limit - 1]}…"
