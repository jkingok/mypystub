"""scripts/macos_store.py: App Store signing and packaging for the macOS app."""

import importlib.util
import plistlib
import sys
import tomllib
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).parent.parent
SCRIPT = ROOT / "scripts" / "macos_store.py"
MACH_O = b"\xcf\xfa\xed\xfe" + b"\0" * 12

pytestmark = pytest.mark.skipif(
    not SCRIPT.exists(), reason="scripts/ is not bundled on device"
)


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("macos_store", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["macos_store"] = module
    spec.loader.exec_module(module)
    return module


def make_app(tmp_path: Path) -> Path:
    app = tmp_path / "MyPyStub.app"
    framework = app / "Contents" / "Frameworks" / "Python.framework"
    dynload = framework / "Versions" / "3.15" / "lib" / "python3.15" / "lib-dynload"
    dynload.mkdir(parents=True)
    (dynload / "_ssl.cpython-315-darwin.so").write_bytes(MACH_O)
    (framework / "Versions" / "3.15" / "Python").write_bytes(MACH_O)
    (framework / "Python").symlink_to("Versions/3.15/Python")
    packages = app / "Contents" / "Resources" / "app_packages" / "lxml"
    packages.mkdir(parents=True)
    (packages / "etree.cpython-315-darwin.so").write_bytes(MACH_O)
    (packages / "__init__.py").write_text("")
    # Mach-O magic is only checked on likely binaries; a .txt never is
    (packages / "notes.txt").write_bytes(MACH_O)
    macos = app / "Contents" / "MacOS"
    macos.mkdir()
    (macos / "MyPyStub").write_bytes(MACH_O)
    with (app / "Contents" / "Info.plist").open("wb") as f:
        plistlib.dump(
            {"CFBundleShortVersionString": "2026.12.11.1", "CFBundleVersion": "1"}, f
        )
    return app


def test_nested_code_is_signed_inside_out(tmp_path: Path) -> None:
    module = load()
    app = make_app(tmp_path)
    targets = [p.relative_to(app).as_posix() for p in module.nested_code(app)]

    framework = "Contents/Frameworks/Python.framework"
    dynload = f"{framework}/Versions/3.15/lib/python3.15/lib-dynload"
    assert set(targets) == {
        f"{dynload}/_ssl.cpython-315-darwin.so",
        f"{framework}/Versions/3.15/Python",
        framework,
        "Contents/Resources/app_packages/lxml/etree.cpython-315-darwin.so",
    }
    # Every framework is signed after everything inside it
    for index, target in enumerate(targets):
        if target.endswith(".framework"):
            assert all(not t.startswith(target + "/") for t in targets[index + 1 :])
    # The app's own executable is signed with the app, not before it
    assert "Contents/MacOS/MyPyStub" not in targets


def test_entitlements_add_the_profile_ids_and_fix_briefcase_keys() -> None:
    module = load()
    briefcase = {
        "com.apple.security.app-sandbox": True,
        "com.apple.security.cs.allow-unsigned-executable-memory": True,
        "com.apple.security.cs.disable-library-validation": False,
        "com.apple.security.personal-information.photo_library": True,
    }
    profile = {
        "Entitlements": {
            "com.apple.application-identifier": "TEAM123.au.id.jking.mypystub",
            "com.apple.developer.team-identifier": "TEAM123",
            "keychain-access-groups": ["TEAM123.*"],
        }
    }
    assert module.store_entitlements(briefcase, profile) == {
        "com.apple.security.app-sandbox": True,
        "com.apple.security.cs.allow-unsigned-executable-memory": True,
        "com.apple.security.personal-information.photos-library": True,
        "com.apple.application-identifier": "TEAM123.au.id.jking.mypystub",
        "com.apple.developer.team-identifier": "TEAM123",
    }


def test_entitlements_refuse_an_unsandboxed_app() -> None:
    module = load()
    profile = {
        "Entitlements": {
            "com.apple.application-identifier": "T.au.id.jking.mypystub",
            "com.apple.developer.team-identifier": "T",
        }
    }
    with pytest.raises(SystemExit, match="app-sandbox"):
        module.store_entitlements({}, profile)


def test_stamp_version_uses_three_numbers_and_the_build(tmp_path: Path) -> None:
    module = load()
    app = make_app(tmp_path)
    module.stamp_version(app, "2026.12.11", "3")
    with (app / "Contents" / "Info.plist").open("rb") as f:
        info = plistlib.load(f)
    assert info["CFBundleShortVersionString"] == "2026.12.11"
    assert info["CFBundleVersion"] == "3"


def test_pyproject_sandboxes_the_store_build_only() -> None:
    """The Xcode format (the App Store build) is sandboxed; `briefcase run` isn't."""
    config = tomllib.loads((ROOT / "pyproject.toml").read_text())
    macos = config["tool"]["briefcase"]["app"]["mypystub"]["macOS"]
    assert "entitlement" not in macos
    xcode = macos["Xcode"]
    assert xcode["entitlement"]["com.apple.security.app-sandbox"] is True
    assert xcode["entitlement"]["com.apple.security.network.client"] is True
    # The Mac App Store refuses an upload without a category
    assert xcode["info"]["LSApplicationCategoryType"].startswith("public.app-category.")


def test_fastfile_uploads_the_pkg_as_a_mac_build() -> None:
    fastfile = (ROOT / "fastlane" / "Fastfile").read_text()
    assert "scripts/macos_store.py" in fastfile
    assert 'app_platform: "osx"' in fastfile
    assert 'platform: "macos"' in fastfile


def test_fastfile_ships_mobile_or_all() -> None:
    """`mobile` is iOS and Android; `all` adds macOS. `both` is gone."""
    fastfile = (ROOT / "fastlane" / "Fastfile").read_text()
    assert 'ship_all(lane_name: "mobile", mac: false' in fastfile
    assert 'ship_all(lane_name: "all", mac: true' in fastfile
    assert "lane :both" not in fastfile
