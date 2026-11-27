"""Saved state that can't be read doesn't stop the app: resume is deleted, config
is moved aside and defaults are used (#358)."""

import json
from pathlib import Path

import pytest

from mypystub import resume
from mypystub import settings as s
from mypystub.resume import SCHEMA


def test_unparseable_resume_is_deleted(tmp_path: Path) -> None:
    path = tmp_path / resume.FILE_NAME
    path.write_text("{not json")
    assert resume.load(path, "1.0") is None
    assert not path.exists()


def test_a_resume_with_bad_fields_is_deleted(tmp_path: Path) -> None:
    path = tmp_path / resume.FILE_NAME
    path.write_text(json.dumps({"schema": SCHEMA, "version": "1.0", "tab": 3}))
    assert resume.load(path, "1.0") is None
    assert not path.exists()


def test_a_resume_from_another_version_is_deleted(tmp_path: Path) -> None:
    path = tmp_path / resume.FILE_NAME
    path.write_text(json.dumps({"schema": SCHEMA, "version": "0.9"}))
    assert resume.load(path, "1.0") is None
    assert not path.exists()  # resume only works within one version


def test_a_missing_resume_is_nothing(tmp_path: Path) -> None:
    assert resume.load(tmp_path / resume.FILE_NAME, "1.0") is None


@pytest.fixture
def config_file(proto, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    settings = proto.settings
    path = tmp_path / "launcher.toml"
    path.write_text(Path(settings.config_defaults).read_text())
    monkeypatch.setattr(settings, "config_file", path)
    return path


def test_an_unparseable_config_is_moved_aside_and_defaults_are_used(
    proto, config_file: Path
) -> None:
    config_file.write_text("this = = is not toml [[[")
    doc = proto.settings._load()
    broken = list(config_file.parent.glob("launcher.toml.broken-*"))
    assert len(broken) == 1 and "this = = is" in broken[0].read_text()
    assert config_file.read_text() == Path(proto.settings.config_defaults).read_text()
    assert doc is not None


def test_a_good_config_is_left_alone(proto, config_file: Path) -> None:
    proto.settings._load()
    assert not list(config_file.parent.glob("launcher.toml.broken-*"))
    assert s  # the module still loads
