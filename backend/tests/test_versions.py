"""What has to be the same in Artwall and in its Home Assistant app."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml

from artwall import __version__
from artwall.catalog.trial_folders import FOLDER, PREFIX
from artwall.core.app_options import DIRECT_PORT

ROOT = Path(__file__).parents[2]
APP = ROOT / "home_assistant"


@pytest.fixture
def config() -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load((APP / "config.yaml").read_text("utf-8"))
    return loaded


def test_every_version_is_the_same(config: dict[str, Any]) -> None:
    """The release's tag is compared by .github/workflows/image.yml."""
    project = tomllib.loads((ROOT / "backend" / "pyproject.toml").read_text("utf-8"))
    assert project["project"]["version"] == __version__
    assert config["version"] == __version__
    changelog = (APP / "CHANGELOG.md").read_text("utf-8")
    versions = re.findall(r"^## (\S+)", changelog, flags=re.MULTILINE)
    # What is new since then waits at the top until the next release names it.
    [latest, *_] = [one for one in versions if one != "Unreleased"]
    assert latest == __version__


def test_the_app_stays_behind_the_login_and_asks_for_nothing_else(
    config: dict[str, Any],
) -> None:
    assert config["environment"] == {
        "INGRESS_GATEWAY": "172.30.32.2",
        "APP_OPTIONS": "/data/options.json",
    }
    assert config["ingress"] is True
    assert config["panel_admin"] is False
    assert config["map"] == [{"type": "media", "read_only": False}]
    # The port without a login is off, twice.
    assert config["ports"] == {f"{DIRECT_PORT}/tcp": None}
    assert config["options"]["direct_port"] is False
    asked = {name for name in config if name.startswith(("host_", "hassio_", "home"))}
    assert (
        asked | (config.keys() & {"privileged", "full_access", "docker_api"}) == set()
    )


def test_pictures_to_add_arrive_and_stay_out_of_the_backup(
    config: dict[str, Any],
) -> None:
    """Home Assistant refuses more than 16 MiB without the first, and says nothing."""
    assert config["ingress_stream"] is True
    left_out = {"pictures-to-add", "pictures-to-add/*", "prints.sqlite3"}
    assert left_out <= set(config["backup_exclude"])


def test_what_a_killed_trial_left_stays_out_of_the_backup(
    config: dict[str, Any],
) -> None:
    """Home Assistant matches the end of a path."""
    copy = Path("data", FOLDER, f"{PREFIX}a1b2c3d4")
    report = Path("data", FOLDER, "trial-2026-12-01-120000.html")
    left_out = config["backup_exclude"]
    assert any(copy.match(one) for one in left_out)
    assert any((copy / "1").match(one) for one in left_out)
    assert not any(report.match(one) for one in left_out)


def test_every_option_is_explained(config: dict[str, Any]) -> None:
    text = (APP / "translations" / "en.yaml").read_text("utf-8")
    words = yaml.safe_load(text)
    assert words["configuration"].keys() == config["schema"].keys()
    assert words["network"].keys() == config["ports"].keys()
    assert config["options"].keys() == config["schema"].keys()


def _paths(words: dict[str, Any], start: str = "") -> set[str]:
    """Every place where the options page has a text."""
    paths: set[str] = set()
    for name, value in words.items():
        assert value, f"{start}{name} has no text"
        place = f"{start}{name}"
        paths |= _paths(value, f"{place}.") if isinstance(value, dict) else {place}
    return paths


def test_the_options_page_has_all_of_its_texts_in_every_language() -> None:
    files = sorted((APP / "translations").glob("*.yaml"))
    paths = {
        file.stem: _paths(yaml.safe_load(file.read_text("utf-8"))) for file in files
    }
    assert "nl" in paths
    for language, there in paths.items():
        assert there == paths["en"], language
