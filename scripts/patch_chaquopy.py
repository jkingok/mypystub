"""Point a Briefcase Android build at a locally built Chaquopy (#273).

Chaquopy fixes the Python patch release for each minor version in its own
``Common.java`` (``PYTHON_VERSIONS``), so a Briefcase build gets whatever patch
its pinned Chaquopy plugin knows: 3.15.0 with Chaquopy 17.2.0, even after
3.15.2 is out. A Chaquopy plugin built from a checkout with that map bumped,
plus the Python target it lists, can be used instead. This script patches the
Gradle project Briefcase made, between ``briefcase create`` and ``briefcase
build``:

- the checkout's ``maven/`` folder becomes the **first** repository, in both
  ``buildscript`` and ``allprojects``, so Gradle takes the local plugin and
  target before Maven Central's official ones;
- with ``CHAQUOPY_PLUGIN_VERSION`` set, the plugin's version is replaced too
  (only when the local build has a version of its own; by default the version
  stays, and the repository order decides).

It does nothing unless ``CHAQUOPY_MAVEN`` is set, so Fastlane and
build_android.py can always call it. A local Chaquopy is for testing, never for
release: Fastlane's upload lanes refuse to run while ``CHAQUOPY_MAVEN`` is set.

    CHAQUOPY_MAVEN=~/Documents/chaquopy/maven uv run scripts/patch_chaquopy.py
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GRADLE = ROOT / "build" / "mypystub" / "android" / "gradle" / "build.gradle"
PLUGIN = re.compile(r"(['\"]com\.chaquo\.python:gradle:)([^'\"]+)(['\"])")
GOOGLE = re.compile(r"^(?P<indent>[ \t]*)google\(\)", re.MULTILINE)
MARKER = "// Local Chaquopy (scripts/patch_chaquopy.py)"


class PatchProblem(Exception):
    """The Gradle file or the local Maven folder isn't as expected."""


def plugin_version(gradle: str) -> str:
    """The Chaquopy plugin version the Gradle file asks for."""
    match = PLUGIN.search(gradle)
    if match is None:
        raise PatchProblem("No com.chaquo.python:gradle classpath line found")
    return match[2]


def local_versions(maven: Path, artifact: str) -> list[str]:
    """Versions of a Chaquopy artifact (``gradle`` or ``target``) in `maven`."""
    folder = maven / "com" / "chaquo" / "python" / artifact
    if not folder.is_dir():
        return []
    return sorted(p.name for p in folder.iterdir() if p.is_dir())


def patch(gradle: str, maven: Path, version: str | None = None) -> str:
    """`gradle` with `maven` first in every repositories block.

    Applying it again changes nothing. `version` replaces the plugin's version.
    """
    if version:
        gradle = PLUGIN.sub(lambda m: f"{m[1]}{version}{m[3]}", gradle)
    if MARKER in gradle:
        return gradle
    if not GOOGLE.search(gradle):
        raise PatchProblem("No google() repository found to put the local one before")
    line = f'maven {{ url "{maven.resolve().as_uri()}" }}  {MARKER}'
    return GOOGLE.sub(lambda m: f"{m['indent']}{line}\n{m[0]}", gradle)


def main(argv: list[str] | None = None) -> int:
    """Patch the Gradle file when ``CHAQUOPY_MAVEN`` is set."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--gradle", type=Path, default=GRADLE)
    args = parser.parse_args(argv)
    setting = os.environ.get("CHAQUOPY_MAVEN", "").strip()
    if not setting:
        return 0
    maven = Path(setting).expanduser()
    version = os.environ.get("CHAQUOPY_PLUGIN_VERSION", "").strip() or None
    try:
        text = args.gradle.read_text(encoding="utf-8")
        wanted = version or plugin_version(text)
        plugins = local_versions(maven, "gradle")
        if wanted not in plugins:
            raise PatchProblem(
                f"{maven} has no Chaquopy plugin {wanted} (it has: "
                f"{', '.join(plugins) or 'none'}). Build it with "
                "`./gradlew gradle:publish` from a checkout of that version's tag."
            )
        args.gradle.write_text(patch(text, maven, version), encoding="utf-8")
    except (OSError, PatchProblem) as problem:
        print(f"patch_chaquopy: {problem}", file=sys.stderr)
        return 1
    targets = ", ".join(local_versions(maven, "target")) or "none"
    print(f"Using local Chaquopy {wanted} from {maven} (Python targets: {targets})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
