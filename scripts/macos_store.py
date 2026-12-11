"""Sign the native macOS app for the Mac App Store and wrap it in a .pkg.

Briefcase builds the macOS Xcode project ad-hoc signed and can package for
Developer ID, but not for the App Store. TestFlight for Mac needs more:

- every nested Mach-O file (Python's lib-dynload, wheels' ``.so`` files) signed
  with the distribution identity, from the inside out, without entitlements;
- the app signed last with its entitlements, which must include the App
  Sandbox and match the embedded Mac App Store provisioning profile;
- a ``.pkg`` signed with the Mac Installer Distribution identity.

The macOS and iOS apps share one bundle ID, so App Store Connect treats them as
one app on two platforms (universal purchase), and TestFlight on a Mac offers
both. Run by the Fastlane ``mac`` lanes on a Mac, after ``briefcase build macOS
Xcode``::

    uv run scripts/macos_store.py --app <MyPyStub.app> --profile <profile> \\
        --entitlements <briefcase entitlements> --version 2026.12.11 --build 1 \\
        --output build/output/MyPyStub.pkg
"""

from __future__ import annotations

import argparse
import logging
import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

MACH_O_MAGIC = {
    b"\xca\xfe\xba\xbe",
    b"\xcf\xfa\xed\xfe",
    b"\xce\xfa\xed\xfe",
    b"\xbe\xba\xfe\xca",
    b"\xfe\xed\xfa\xcf",
    b"\xfe\xed\xfa\xce",
}

# Briefcase 0.4.8 writes the photo library permission with a key Apple doesn't
# know; App Store validation rejects unknown entitlements.
RENAMED_ENTITLEMENTS = {
    "com.apple.security.personal-information.photo_library": (
        "com.apple.security.personal-information.photos-library"
    ),
}

SANDBOX = "com.apple.security.app-sandbox"
APP_ID = "com.apple.application-identifier"
TEAM_ID = "com.apple.developer.team-identifier"

DEFAULT_IDENTITY = "Apple Distribution"
DEFAULT_INSTALLER_IDENTITY = "3rd Party Mac Developer Installer"


def is_mach_o(path: Path) -> bool:
    """Return whether ``path`` is a Mach-O file (the same test Briefcase uses)."""
    if path.is_dir() or path.is_symlink():
        return False
    if not (os.access(path, os.X_OK) or path.suffix.lower() in {".so", ".dylib", ""}):
        return False
    with path.open("rb") as f:
        return f.read(4) in MACH_O_MAGIC


def nested_code(app: Path) -> list[Path]:
    """Return the code inside ``app`` to sign before it, innermost first.

    That is every Mach-O file and framework under Contents/Resources and
    Contents/Frameworks, not the app's own executable. Deeper paths come first,
    and in one folder files come before the bundles that hold them, so each
    framework is sealed after its contents.
    """
    targets: list[Path] = []
    for folder in (app / "Contents" / "Resources", app / "Contents" / "Frameworks"):
        if not folder.is_dir():
            continue
        for path in folder.rglob("*"):
            if path.is_symlink():
                continue
            is_bundle = path.is_dir() and path.suffix in {".framework", ".app"}
            if is_bundle or (path.is_file() and is_mach_o(path)):
                targets.append(path)

    def order(path: Path) -> tuple[int, int, str]:
        is_bundle = 1 if path.is_dir() else 0
        return (-len(path.parts), is_bundle, str(path))

    return sorted(targets, key=order)


def read_profile(profile: Path) -> dict[str, Any]:
    """Decode a provisioning profile (a CMS-signed plist) with ``security``."""
    result = subprocess.run(
        ["security", "cms", "-D", "-i", str(profile)],
        check=True,
        capture_output=True,
    )
    return plistlib.loads(result.stdout)


def store_entitlements(
    briefcase: dict[str, Any], profile: dict[str, Any]
) -> dict[str, Any]:
    """Return the app's entitlements for the App Store.

    Starts from what Briefcase generated (pyproject.toml's permissions and
    ``entitlement.*`` keys), drops the ones set false, fixes keys Briefcase
    misspells, and adds the App ID and team from the profile. The sandbox must
    be on: the App Store refuses an app without it.
    """
    entitlements = {
        RENAMED_ENTITLEMENTS.get(key, key): value
        for key, value in briefcase.items()
        if value is not False
    }
    if entitlements.get(SANDBOX) is not True:
        raise SystemExit(
            f"{SANDBOX} must be true for the App Store: set it in pyproject.toml "
            "under [tool.briefcase.app.mypystub.macOS.Xcode]"
        )
    granted = profile.get("Entitlements", {})
    for key in (APP_ID, TEAM_ID):
        if key not in granted:
            raise SystemExit(f"The provisioning profile has no {key}")
        entitlements[key] = granted[key]
    return entitlements


def stamp_version(app: Path, version: str, build: str) -> None:
    """Set the App Store version and build number in the app's Info.plist.

    Briefcase writes the Python version (four numbers), but
    CFBundleShortVersionString takes at most three.
    """
    info_path = app / "Contents" / "Info.plist"
    with info_path.open("rb") as f:
        info = plistlib.load(f)
    info["CFBundleShortVersionString"] = version
    info["CFBundleVersion"] = build
    with info_path.open("wb") as f:
        plistlib.dump(info, f)


def codesign(path: Path, identity: str, entitlements: Path | None = None) -> None:
    """Sign one file or bundle, replacing any signature it has."""
    command = ["codesign", "--force", "--sign", identity, "--options", "runtime"]
    if entitlements is not None:
        command += ["--entitlements", str(entitlements)]
    command.append(str(path))
    result = subprocess.run(command, check=False, capture_output=True, text=True)
    if result.returncode != 0:
        # Briefcase skips the same two: files with Mach-O magic that aren't,
        # and folders named .framework that aren't frameworks
        if any(
            message in result.stderr
            for message in (
                "unsupported format for signature",
                "bundle format unrecognized, invalid, or unsuitable",
            )
        ):
            logger.info("Not signing %s: %s", path, result.stderr.strip())
            return
        raise SystemExit(f"codesign failed for {path}:\n{result.stderr}")


def sign_app(
    app: Path, identity: str, profile: Path, entitlements: dict[str, Any]
) -> None:
    """Embed the profile, then sign the nested code and finally the app."""
    shutil.copyfile(profile, app / "Contents" / "embedded.provisionprofile")
    targets = nested_code(app)
    logger.info("Signing %d nested items in %s", len(targets), app.name)
    for target in targets:
        codesign(target, identity)
    entitlements_path = app.parent / f"{app.stem}.store.entitlements"
    with entitlements_path.open("wb") as f:
        plistlib.dump(entitlements, f)
    codesign(app, identity, entitlements_path)
    subprocess.run(
        ["codesign", "--verify", "--deep", "--strict", "--verbose=2", str(app)],
        check=True,
    )


def build_pkg(app: Path, installer_identity: str, output: Path) -> None:
    """Wrap the signed app in an installer package for App Store Connect."""
    output.parent.mkdir(parents=True, exist_ok=True)
    output.unlink(missing_ok=True)
    subprocess.run(
        [
            "productbuild",
            "--component",
            str(app),
            "/Applications",
            "--sign",
            installer_identity,
            str(output),
        ],
        check=True,
    )


def main(argv: list[str] | None = None) -> int:
    """Stamp, sign and package the app named on the command line."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--app", type=Path, required=True)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--entitlements", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--build", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--identity", default=os.environ.get("MAC_SIGNING_IDENTITY", DEFAULT_IDENTITY)
    )
    parser.add_argument(
        "--installer-identity",
        default=os.environ.get("MAC_INSTALLER_IDENTITY", DEFAULT_INSTALLER_IDENTITY),
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    with args.entitlements.open("rb") as f:
        briefcase = plistlib.load(f)
    entitlements = store_entitlements(briefcase, read_profile(args.profile))
    stamp_version(args.app, args.version, args.build)
    sign_app(args.app, args.identity, args.profile, entitlements)
    build_pkg(args.app, args.installer_identity, args.output)
    logger.info("Wrote %s", args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
