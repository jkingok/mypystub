# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "packaging",
#     "tomli; python_version < '3.11'",
# ]
# ///
"""Keep the BeeWare mobile-wheel requires lists in pyproject.toml up to date.

Usage:
    python mobile_wheels.py            update pyproject.toml for ios and android
    python mobile_wheels.py ios        print the ios list only, change nothing
    python mobile_wheels.py android    print the android list only, change nothing

The requires lists in pyproject.toml act as a cache:
  - A package already listed with no python_version cap is kept, and PyPI is
    not contacted for it.
  - A package listed with a python_version cap is checked on PyPI, so the cap
    can be dropped if the newest release now supports the newest CPython.
  - A package not listed yet is looked up on PyPI and added.
Entries that are not in the BeeWare "success" list are left alone.
Before pyproject.toml is changed, a copy is saved as pyproject.toml.bak.
"""

import json
import platform
import re
import shutil
import sys
import urllib.error
import urllib.request
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name
from packaging.version import InvalidVersion, Version

RESULTS_URL = "https://beeware.org/mobile-wheels/results.json"
PYTHON_RELEASES_URL = (
    "https://www.python.org/api/v2/downloads/release/?is_published=true"
)
PYPI_URL = "https://pypi.org/pypi/{}/json"
PYPROJECT = Path("pyproject.toml")
RELEASE_NAME = re.compile(r"Python (\d+\.\d+\.\d+\S*)")

# How each platform's wheel tags look, and the briefcase table name for it.
TARGETS = {
    "ios": {"prefix": "ios_", "section": "iOS", "arm": "arm64", "x86": "x86_64"},
    "android": {
        "prefix": "android_",
        "section": "android",
        "arm": "arm64",
        "x86": "x86_64",
    },
}


def fetch_json(url):
    with urllib.request.urlopen(url, timeout=60) as response:
        return json.load(response)


def release_version(name: str) -> Version | None:
    """The version in a python.org release name such as "Python 3.15.2"."""
    match = RELEASE_NAME.fullmatch(name.strip())
    if not match:
        return None
    try:
        return Version(match.group(1))
    except InvalidVersion:
        return None


def python_status(releases: Iterable[Mapping[str, Any]], current: str) -> Version:
    """Compare `current` with python.org's list of published releases."""
    running = Version(current)
    branch = running.release[:2]
    versions = [v for r in releases if (v := release_version(str(r.get("name", ""))))]
    finals = [v for v in versions if not v.is_prerelease]
    return max((v for v in finals if v.release[:2] > branch), default=running)


def check_python() -> Version:
    """Fetch python.org's releases and compare them with `current`."""
    current = platform.python_version()
    return python_status(fetch_json(PYTHON_RELEASES_URL), current)


# ---------- reading wheels from PyPI data ----------


def wheel_tags(filename):
    """(python, abi, platform) from a wheel filename. The last three parts are always these."""
    parts = filename[: -len(".whl")].split("-")
    return parts[-3], parts[-2], parts[-1]


def platform_wheels(files, platform):
    prefix = TARGETS[platform]["prefix"]
    found = []
    for item in files:
        if not item["filename"].endswith(".whl"):
            continue
        py, abi, plat = wheel_tags(item["filename"])
        if any(tag.startswith(prefix) for tag in plat.split(".")):
            found.append((py, abi, plat))
    return found


def has_arm_and_x86(wheels, platform):
    cfg = TARGETS[platform]
    has_arm = any(cfg["arm"] in plat for _, _, plat in wheels)
    has_x86 = any(cfg["x86"] in plat for _, _, plat in wheels)
    return has_arm and has_x86


def python_minors(wheels):
    """(uses_stable_abi, [CPython minor versions]). A stable-ABI (abi3) wheel also
    runs on newer Pythons, so it is never capped."""
    stable, minors = False, []
    for py, abi, _ in wheels:
        if "abi3" in abi:
            stable = True
        match = re.fullmatch(r"cp3(\d+)", py)
        if match:
            minors.append(int(match.group(1)))
    return stable, minors


def build_line(name, platform, newest_python, info, testing=False):
    """A requires string for one package from its PyPI JSON, or a '#' comment if it can't be made."""
    releases = {}
    for version_text, files in info["releases"].items():
        try:
            version = Version(version_text)
        except InvalidVersion:
            continue
        if version.is_prerelease:
            continue
        live = [f for f in files if not f.get("yanked")]
        if live:
            releases[version] = live
    if not releases:
        return f"# {name}: no usable releases on PyPI"

    versions = sorted(releases)
    earliest = next(
        (
            v
            for v in versions
            if has_arm_and_x86(platform_wheels(releases[v], platform), platform)
        ),
        None,
    )
    if earliest is None:
        return f"# {name}: no release has both arm64 and x86_64 {platform} wheels"

    newest = versions[-1]
    newest_wheels = platform_wheels(releases[newest], platform)
    if not newest_wheels:
        return (
            f"# {name}: newest release {newest} has no {platform} wheels, check by hand"
        )
    if testing:
        print(newest_wheels)

    line = f"{name} >= {earliest}"
    stable, newest_minors = python_minors(newest_wheels)
    all_minors = [
        minor
        for version in versions
        for minor in python_minors(platform_wheels(releases[version], platform))[1]
    ]
    if (
        not stable
        and newest_minors
        and all_minors
        and max(newest_minors) < newest_python.minor
    ):
        line += f"; python_version <= '3.{max(newest_minors)}'"
    if testing:
        print(stable, newest_minors)
    return line


def pypi_info(name, cache):
    """PyPI JSON for a package, fetched at most once per run. An int means an HTTP error code."""
    if name not in cache:
        try:
            cache[name] = fetch_json(PYPI_URL.format(name))
        except urllib.error.HTTPError as err:
            cache[name] = err.code
    return cache[name]


# ---------- the pyproject.toml cache ----------


def parse_existing(lines):
    """Map canonical name -> (original text, has a python_version cap)."""
    found = {}
    for text in lines:
        try:
            req = Requirement(text)
        except InvalidRequirement:
            continue
        capped = req.marker is not None and "python_version" in str(req.marker)
        found[canonicalize_name(req.name)] = (text, capped)
    return found


def merge(existing, success, platform, newest, cache, testing=False):
    """The updated list for one app and platform, plus any '#' notes."""
    result = list(existing)
    current = parse_existing(existing)
    notes = []
    for name in success:
        key = canonicalize_name(name)
        if key in current and not current[key][1]:
            continue  # already listed with no cap: trust the cache, no PyPI call
        info = pypi_info(name, cache)
        if isinstance(info, int):
            notes.append(f"# {name}: PyPI returned {info}")
            continue
        line = build_line(name, platform, newest, info, testing)
        if line.startswith("#"):
            notes.append(line)
            continue
        if key in current:
            result[result.index(current[key][0])] = line
        else:
            result.append(line)
    return result, notes


def app_sections(data, platform):
    """{app name: its current requires list} for every app with this platform's table."""
    out = {}
    apps = data.get("tool", {}).get("briefcase", {}).get("app", {})
    for app_name, app in apps.items():
        section = app.get(TARGETS[platform]["section"])
        if section is not None:
            out[app_name] = list(section.get("requires", []))
    return out


def render(lines):
    if not lines:
        return "requires = []"
    body = "\n".join(f"    {json.dumps(line)}," for line in lines)
    return f"requires = [\n{body}\n]"


def replace_requires(text, app_name, section, lines):
    """Rewrite the requires array inside [tool.briefcase.app.<app>.<section>]."""
    header = re.compile(
        rf"^\[tool\.briefcase\.app\.{re.escape(app_name)}\.{re.escape(section)}\][ \t]*$",
        re.MULTILINE,
    )
    match = header.search(text)
    if not match:
        raise SystemExit(f"Could not find [tool.briefcase.app.{app_name}.{section}]")
    start = match.end()
    following = re.search(r"^\[", text[start:], re.MULTILINE)
    end = start + following.start() if following else len(text)
    body = text[start:end]

    rendered = render(lines)
    existing = re.search(r"^requires\s*=\s*\[.*?\]", body, re.MULTILINE | re.DOTALL)
    if existing:
        body = body[: existing.start()] + rendered + body[existing.end() :]
    else:
        body = "\n" + rendered + body
    return text[:start] + body + text[end:]


# ---------- main ----------


def main():
    args = sys.argv[1:]
    if args and args[0] not in [*TARGETS, "test"]:
        raise SystemExit("Usage: python mobile_wheels.py [ios|android|test <package>]")
    only = args[0] if args else None
    newest = check_python()
    if only == "test":
        package = args[1]
        for i in list(TARGETS):
            print(merge([], [package], i, newest, {}, True))
        return
    platforms = [only] if only else list(TARGETS)

    results = fetch_json(RESULTS_URL)["data"]
    text = PYPROJECT.read_text(encoding="utf-8") if PYPROJECT.exists() else None
    data = tomllib.loads(text) if text else {}
    cache = {}
    new_text = text

    for target_platform in platforms:
        success = [
            entry["name"]
            for entry in results
            if entry.get(target_platform) == "success"
        ]
        sections = app_sections(data, target_platform) or {None: []}
        for app_name, existing in sections.items():
            final, notes = merge(existing, success, target_platform, newest, cache)
            label = f"{target_platform}" + (f" ({app_name})" if app_name else "")
            for note in notes:
                print(note)
            if only or text is None or app_name is None:
                print(f"# {label}")
                for line in final:
                    print(f"    {json.dumps(line)},")
            else:
                new_text = replace_requires(
                    new_text, app_name, TARGETS[target_platform]["section"], final
                )
                print(f"# {label}: {len(final)} requires lines")

    if not only and text is not None and new_text != text:
        shutil.copy(PYPROJECT, PYPROJECT.with_suffix(".toml.bak"))
        PYPROJECT.write_text(new_text, encoding="utf-8")
        print("Updated pyproject.toml (previous copy saved as pyproject.toml.bak)")


if __name__ == "__main__":
    main()
