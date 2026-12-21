"""Connecting the Curator's model: its settings, stored apart from the catalog."""

from __future__ import annotations

import json
import stat

import pytest
from fastapi.testclient import TestClient
from httpx import Response

from artwall.core.config import Settings
from support.client import ClientFactory


def test_without_a_model_nothing_is_connected(client: TestClient) -> None:
    """Showing pictures is on by default, and two works at the same time."""
    answer = client.get("/api/curator/model").json()
    assert answer == {
        "connected": False,
        "address": "",
        "model": "",
        "has_key": False,
        "show_pictures": True,
        "at_once": 2,
        "test": None,
        "use_anyway": False,
    }


ADDRESS = "http://192.168.1.20:8000/v1"
SECRET = "sk-very-secret-key-1234"


def model_settings(**changes: object) -> dict[str, object]:
    """Return settings for a model on the local network."""
    return {
        "address": ADDRESS,
        "model": "qwen3-vl-8b",
        "show_pictures": False,
        "at_once": 4,
        **changes,
    }


def test_settings_are_stored_for_this_user_only(
    client_factory: ClientFactory, settings: Settings
) -> None:
    """They outlive a restart, and the file is closed to other users."""
    with client_factory() as client:
        response = client.put("/api/curator/model", json=model_settings(key=SECRET))
        assert response.status_code == 200, response.text
        assert SECRET not in response.text
    with client_factory() as client:
        answer = client.get("/api/curator/model").json()
    assert answer["connected"] is True
    assert answer["address"] == ADDRESS
    assert answer["model"] == "qwen3-vl-8b"
    assert answer["has_key"] is True
    assert answer["show_pictures"] is False
    assert answer["at_once"] == 4
    assert SECRET not in json.dumps(answer)
    stored = settings.data_dir / "curator_model.json"
    assert stat.S_IMODE(stored.stat().st_mode) == 0o600


def refused_fields(response: Response) -> dict[str, str]:
    """Return what is wrong, by field."""
    assert response.status_code == 422, response.text
    return {one["loc"][-1]: one["msg"] for one in response.json()["detail"]}


@pytest.mark.parametrize(
    "address",
    [
        "ftp://192.168.1.20/v1",
        "file:///etc/passwd",
        "192.168.1.20:8000",
        "http://",
        "http://[abc",
        "http://192.168.1.20:port/v1",
        "http://user:password@192.168.1.20/v1",
    ],
)
def test_only_web_addresses_are_accepted(client: TestClient, address: str) -> None:
    """With http or https, and a computer to go to."""
    response = client.put("/api/curator/model", json=model_settings(address=address))
    assert "address" in refused_fields(response)
    assert client.get("/api/curator/model").json()["connected"] is False


@pytest.mark.parametrize(
    "address",
    [
        "http://192.168.1.20:8000/v1",
        "https://api.example.com/v1",
        "http://localhost:11434/v1",
    ],
)
def test_local_and_hosted_addresses_are_accepted(
    client: TestClient, address: str
) -> None:
    response = client.put("/api/curator/model", json=model_settings(address=address))
    assert response.status_code == 200, response.text
    assert response.json()["address"] == address


def test_key_is_kept_replaced_or_removed(client: TestClient) -> None:
    """Without a key in the settings, the stored one stays."""
    client.put("/api/curator/model", json=model_settings(key=SECRET))
    kept = client.put("/api/curator/model", json=model_settings(model="other"))
    assert kept.json()["has_key"] is True
    removed = client.put("/api/curator/model", json=model_settings(key=None))
    assert removed.json()["has_key"] is False


def test_key_does_not_go_along_to_another_server(client: TestClient) -> None:
    """A changed address asks for the key again, or for removing it."""
    client.put("/api/curator/model", json=model_settings(key=SECRET))
    moved = model_settings(address="https://api.example.com/v1")
    assert "key" in refused_fields(client.put("/api/curator/model", json=moved))
    replaced = client.put("/api/curator/model", json={**moved, "key": "new"})
    assert replaced.json()["has_key"] is True
    same_server = model_settings(address="https://api.example.com/v2")
    assert client.put("/api/curator/model", json=same_server).status_code == 200


def test_emptied_settings_remove_the_model(
    client: TestClient, settings: Settings
) -> None:
    """With the key, so that nothing of it is left on the computer."""
    client.put("/api/curator/model", json=model_settings(key=SECRET))
    response = client.delete("/api/curator/model")
    assert response.status_code == 204
    assert client.get("/api/curator/model").json()["has_key"] is False
    assert not (settings.data_dir / "curator_model.json").exists()
