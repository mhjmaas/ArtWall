"""API coverage for the practice sender, which stands in while there is no Frame."""

from __future__ import annotations

import logging
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.core.codes import told
from support.frame_requests import works


def test_without_a_frame_there_is_a_sample_of_mats(client: TestClient) -> None:
    """So that the interface can show how a mat looks."""
    sender = client.get("/api/sender").json()

    assert sender["practice"] is True
    assert [mat["name"] for mat in sender["mat_types"]] == ["Thin", "Shadowbox", "Wide"]
    widths = [mat["width_percent"] for mat in sender["mat_types"]]
    assert widths == [5.0, 11.0, 14.0]
    assert sender["default_mat_type"] == "shadowbox"
    names = [color["name"] for color in sender["mat_colors"]]
    assert names == "Polar Warm Antique Sage Seafoam Navy Burgundy Black".split()
    navy = {"id": "navy", "name": "Navy", "value": "#27344a"}
    assert sender["mat_colors"][5] == navy


@pytest.mark.parametrize("mat", [None, {"type": "shadowbox", "color": "navy"}])
def test_practice_send_logs_the_request_and_contacts_no_tv(
    client: TestClient, caplog: pytest.LogCaptureFixture, mat: dict[str, str] | None
) -> None:
    """The result says that it was practice, and the log what was asked for."""
    artwork_id = works(client)[0]["id"]
    with caplog.at_level(logging.INFO, logger="artwall"):
        response = client.post(
            f"/api/art/{artwork_id}/send", json={"frame": None, "mat": mat}
        )

    assert response.status_code == 200
    assert response.json()["practice"] is True
    assert response.json()["message"] == told("practice-sent")
    (message,) = [text for text in caplog.messages if "ractice send" in text]
    assert artwork_id in message
    assert ("shadowbox" in message and "navy" in message) == (mat is not None)


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"mat": None},
        {"frame": None},
        {"frame": None, "mat": {"type": "shadowbox"}},
        {"frame": None, "mat": {"type": "gilded", "color": "navy"}},
        {"frame": None, "mat": {"type": "shadowbox", "color": "mauve"}},
    ],
)
def test_send_refuses_what_is_not_said_or_does_not_exist(
    client: TestClient, body: dict[str, Any]
) -> None:
    """No Frame and no mat are choices too, and a mat is one that exists."""
    response = client.post(f"/api/art/{works(client)[0]['id']}/send", json=body)
    assert response.status_code == 422


def test_send_of_an_unknown_artwork_is_not_found(client: TestClient) -> None:
    """Nothing is sent for an artwork that the catalog does not have."""
    body = {"frame": None, "mat": None}
    response = client.post("/api/art/missing/send", json=body)
    assert response.status_code == 404
