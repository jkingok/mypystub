"""scripts/patch_chaquopy.py: use a locally built Chaquopy in a Briefcase build."""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).parent.parent / "scripts" / "patch_chaquopy.py"

pytestmark = pytest.mark.skipif(
    not SCRIPT.exists(), reason="scripts/ is not bundled on device"
)

# The shape of briefcase-android-gradle-template's top-level build.gradle
GRADLE = """\
buildscript {
    repositories {
        google()
        mavenCentral()
    }
    dependencies {
        classpath 'com.android.tools.build:gradle:9.3.1'
        classpath 'com.chaquo.python:gradle:17.2.0'
    }
}

allprojects {
    repositories {
        google()
        mavenCentral()
    }
}
"""


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("patch_chaquopy", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def maven(tmp_path: Path) -> Path:
    """A Chaquopy checkout's maven/ folder with plugin 17.2.0 and a 3.15.2 target."""
    root = tmp_path / "chaquopy" / "maven"
    (root / "com/chaquo/python/gradle/17.2.0").mkdir(parents=True)
    (root / "com/chaquo/python/target/3.15.2-0").mkdir(parents=True)
    return root


def test_the_local_repository_comes_first_everywhere(maven: Path) -> None:
    patched = load().patch(GRADLE, maven)
    url = maven.resolve().as_uri()
    lines = [line.strip() for line in patched.splitlines()]
    firsts = [i for i, line in enumerate(lines) if line.startswith("maven {")]
    assert len(firsts) == 2
    for index in firsts:
        assert url in lines[index] and lines[index + 1] == "google()"
    assert "'com.chaquo.python:gradle:17.2.0'" in patched  # version unchanged


def test_patching_twice_changes_nothing(maven: Path) -> None:
    script = load()
    once = script.patch(GRADLE, maven)
    assert script.patch(once, maven) == once


def test_a_plugin_version_of_its_own(maven: Path) -> None:
    patched = load().patch(GRADLE, maven, version="17.2.0-jk1")
    assert "'com.chaquo.python:gradle:17.2.0-jk1'" in patched


def test_nothing_happens_without_the_setting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gradle = tmp_path / "build.gradle"
    gradle.write_text(GRADLE)
    monkeypatch.delenv("CHAQUOPY_MAVEN", raising=False)
    assert load().main(["--gradle", str(gradle)]) == 0
    assert gradle.read_text() == GRADLE


def test_main_patches_with_the_setting(
    tmp_path: Path, maven: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    gradle = tmp_path / "build.gradle"
    gradle.write_text(GRADLE)
    monkeypatch.setenv("CHAQUOPY_MAVEN", str(maven))
    monkeypatch.delenv("CHAQUOPY_PLUGIN_VERSION", raising=False)
    assert load().main(["--gradle", str(gradle)]) == 0
    assert maven.resolve().as_uri() in gradle.read_text()
    assert "Python targets: 3.15.2-0" in capsys.readouterr().out


def test_a_missing_plugin_build_is_refused(
    tmp_path: Path, maven: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    """Without the plugin, Gradle would quietly use Maven Central's."""
    gradle = tmp_path / "build.gradle"
    gradle.write_text(GRADLE.replace("17.2.0", "17.3.0"))
    monkeypatch.setenv("CHAQUOPY_MAVEN", str(maven))
    assert load().main(["--gradle", str(gradle)]) == 1
    assert gradle.read_text() == GRADLE.replace("17.2.0", "17.3.0")
    assert "no Chaquopy plugin 17.3.0" in capsys.readouterr().err


def test_an_unexpected_gradle_file_is_refused(maven: Path) -> None:
    script = load()
    with pytest.raises(script.PatchProblem):
        script.plugin_version("nothing here")
    with pytest.raises(script.PatchProblem):
        script.patch("repositories { mavenCentral() }", maven)


def test_fastlane_refuses_uploads_with_a_local_chaquopy() -> None:
    fastfile = (SCRIPT.parent.parent / "fastlane" / "Fastfile").read_text()
    check = fastfile[fastfile.index("def check_android_env") :]
    check = check[: check.index("\nend\n")]
    assert 'ENV["CHAQUOPY_MAVEN"]' in check and "user_error!" in check
    assert "scripts/patch_chaquopy.py" in fastfile
