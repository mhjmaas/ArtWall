"""The options that a user chooses in Home Assistant."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from artwall.core.config import Settings
from artwall.core.exceptions import StartError


@pytest.fixture
def options(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    file = tmp_path / "options.json"
    monkeypatch.setenv("APP_OPTIONS", str(file))
    monkeypatch.setenv("ART_ROOT", "/art")
    monkeypatch.setenv("INGRESS_GATEWAY", "172.30.32.2")
    return file


def read(tmp_path: Path) -> Settings:
    return Settings.from_env(tmp_path / "no.env")


def test_the_art_folder_is_the_one_that_was_chosen(
    options: Path, tmp_path: Path
) -> None:
    options.write_text(json.dumps({"art_folder": "/media/art", "direct_port": False}))

    settings = read(tmp_path)

    assert settings.art_root == Path("/media/art").resolve()
    assert settings.gateway == "172.30.32.2"
    assert settings.direct_port is None


def test_the_direct_port_is_there_once_it_is_switched_on(
    options: Path, tmp_path: Path
) -> None:
    options.write_text(json.dumps({"art_folder": "/media/art", "direct_port": True}))

    assert read(tmp_path).direct_port == 8098


@pytest.mark.parametrize(
    "content", ["", "[]", "{}", '{"art_folder": ""}', '{"art_folder": 3}']
)
def test_options_that_cannot_be_used_are_named(
    options: Path, tmp_path: Path, content: str
) -> None:
    options.write_text(content)

    with pytest.raises(StartError, match="art folder"):
        read(tmp_path)


def test_without_options_there_is_no_gateway(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("APP_OPTIONS", "INGRESS_GATEWAY"):
        monkeypatch.setenv(name, "")

    settings = read(tmp_path)

    assert settings.gateway is None
    assert settings.direct_port is None
