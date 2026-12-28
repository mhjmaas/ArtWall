"""Connecting the Curator's model: its settings, stored apart from the catalog."""

from __future__ import annotations

import json
import stat
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.codes import told
from artwall.core.config import Settings
from support.client import ClientFactory
from support.fake_model import open_model
from support.told_codes import refused_fields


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


def test_environment_connection_prefills_and_can_be_removed(
    settings: Settings,
) -> None:
    configured = replace(
        settings,
        curator_address=ADDRESS,
        curator_model="qwen3-vl-8b",
        curator_key=SECRET,
    )
    with TestClient(create_app(configured)) as client:
        answer = client.get("/api/curator/model").json()
        assert answer["address"] == ADDRESS
        assert answer["model"] == "qwen3-vl-8b"
        assert answer["connected"] is True
        assert answer["has_key"] is True
        assert SECRET not in json.dumps(answer)
        assert not (settings.data_dir / "curator_model.json").exists()

        assert client.delete("/api/curator/model").status_code == 204
        assert client.get("/api/curator/model").json()["connected"] is False


def test_the_environment_key_is_used_for_the_connection_check(
    settings: Settings,
) -> None:
    with open_model(key=SECRET, names=["hosted-model"]) as model:
        configured = replace(
            settings,
            curator_address=model.address,
            curator_model=model.name,
            curator_key=SECRET,
        )
        with TestClient(create_app(configured)) as client:
            response = client.post(
                "/api/curator/model/names", json={"address": model.address}
            )
            assert response.status_code == 200, response.text
            assert response.json()["names"] == ["hosted-model"]
        assert model.requests[0]["headers"]["authorization"] == f"Bearer {SECRET}"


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
    told_of = refused_fields(response)["address"]["code"]
    has_password = "password" in address
    assert told_of == (
        "key-in-model-address" if has_password else "model-address-not-accepted"
    )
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


def test_a_key_that_cannot_be_sent(client: TestClient) -> None:
    """Such as one that was copied while it was shortened with an ellipsis."""
    response = client.put("/api/curator/model", json=model_settings(key="sk-12…"))
    assert refused_fields(response) == {"key": told("model-key-not-accepted")}


def test_a_test_that_was_stored_before_still_reads(
    client: TestClient, settings: Settings
) -> None:
    """A problem had one text then. The model and its key are never lost for it."""
    failed = {
        "lines": [{"id": "answers", "passed": False, "note": "Nothing answers."}],
        "problem": {"part": "address", "message": "Nothing answers. Check it."},
    }
    connection = {"address": ADDRESS, "model": "qwen3", "key": SECRET}
    (settings.data_dir / "curator_model.json").write_text(
        json.dumps({"connection": connection, "test": failed, "use_anyway": True})
    )
    stored = client.get("/api/curator/model").json()
    assert (stored["model"], stored["has_key"]) == ("qwen3", True)
    assert stored["test"]["problem"] == "address"
    assert stored["use_anyway"] is True


def test_key_does_not_go_along_to_another_server(client: TestClient) -> None:
    """A changed address asks for the key again, or for removing it."""
    client.put("/api/curator/model", json=model_settings(key=SECRET))
    moved = model_settings(address="https://api.example.com/v1")
    refused = refused_fields(client.put("/api/curator/model", json=moved))
    assert refused == {"key": told("key-for-other-server")}
    replaced = client.put("/api/curator/model", json={**moved, "key": "new"})
    assert replaced.json()["has_key"] is True
    same_server = model_settings(address="https://api.example.com/v2")
    assert client.put("/api/curator/model", json=same_server).status_code == 200


def test_a_key_that_is_entered_before_the_address(client: TestClient) -> None:
    """It belongs to no server yet, so it goes with the first address."""
    client.put("/api/curator/model", json=model_settings(address="", key=SECRET))
    first = client.put("/api/curator/model", json=model_settings())
    assert first.status_code == 200, first.text
    assert first.json()["has_key"] is True
    moved = model_settings(address="https://api.example.com/v1")
    assert "key" in refused_fields(client.put("/api/curator/model", json=moved))


def test_emptied_settings_remove_the_model(
    client: TestClient, settings: Settings
) -> None:
    """With the key, so that nothing of it is left on the computer."""
    client.put("/api/curator/model", json=model_settings(key=SECRET))
    response = client.delete("/api/curator/model")
    assert response.status_code == 204
    assert client.get("/api/curator/model").json()["has_key"] is False
    assert not (settings.data_dir / "curator_model.json").exists()
