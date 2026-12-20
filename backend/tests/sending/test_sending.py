"""API coverage for sending artwork and for what a practice send tells."""

from __future__ import annotations

import logging
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.artworks.record import ArtworkRecord
from artwall.core.config import Settings
from artwall.sending.mock import MockSender
from artwall.sending.sender import (
    SenderDescription,
    SendError,
    SendOptions,
    SendResult,
)
from support.client import wait_for_initial_scan

PRACTICE_MESSAGE = (
    "Practice send finished. No TV was contacted, because no Frame is connected yet."
)


class BrokenSender(MockSender):
    """A sender whose Frame does not answer."""

    async def send(self, artwork: ArtworkRecord, options: SendOptions) -> SendResult:
        raise SendError("The Frame does not answer.")


class UnknownSender(MockSender):
    """A sender that cannot tell which mats there are."""

    async def describe(self) -> SenderDescription:
        raise SendError("The Frame does not answer.")


def first_id(client: TestClient) -> str:
    """Return the Artwork ID of the first artwork on the wall."""
    artwork_id: str = client.get("/api/art").json()["items"][0]["id"]
    return artwork_id


def test_sender_tells_which_mats_exist(client: TestClient) -> None:
    """The interface learns everything it draws and offers from the sender."""
    sender = client.get("/api/sender").json()

    assert sender["practice"] is True
    assert sender["target"] is None
    assert [mat["name"] for mat in sender["mat_types"]] == ["Thin", "Shadowbox", "Wide"]
    widths = [mat["width_percent"] for mat in sender["mat_types"]]
    assert widths == [2.6, 6, 10.5]
    assert sender["default_mat_type"] == "shadowbox"
    assert [color["name"] for color in sender["mat_colors"]] == [
        "Polar",
        "Warm",
        "Antique",
        "Sage",
        "Seafoam",
        "Navy",
        "Burgundy",
        "Black",
    ]
    assert sender["mat_colors"][5] == {
        "id": "navy",
        "name": "Navy",
        "value": "#27344a",
    }


@pytest.mark.parametrize("mat", [None, {"type": "shadowbox", "color": "navy"}])
def test_practice_send_logs_the_request_and_contacts_no_tv(
    client: TestClient, caplog: pytest.LogCaptureFixture, mat: dict[str, str] | None
) -> None:
    """The result says that it was practice, and the log what was asked for."""
    artwork_id = first_id(client)
    with caplog.at_level(logging.INFO, logger="artwall"):
        response = client.post(f"/api/art/{artwork_id}/send", json={"mat": mat})

    assert response.status_code == 200
    assert response.json() == {"practice": True, "message": PRACTICE_MESSAGE}
    (message,) = [text for text in caplog.messages if "ractice send" in text]
    assert artwork_id in message
    assert ("shadowbox" in message and "navy" in message) == (mat is not None)


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"mat": {"type": "shadowbox"}},
        {"mat": {"type": "gilded", "color": "navy"}},
        {"mat": {"type": "shadowbox", "color": "mauve"}},
    ],
)
def test_send_refuses_mats_that_the_sender_does_not_have(
    client: TestClient, body: dict[str, Any]
) -> None:
    """A mat is left out on purpose, or is one that exists."""
    response = client.post(f"/api/art/{first_id(client)}/send", json=body)
    assert response.status_code == 422


def test_send_of_an_unknown_artwork_is_not_found(client: TestClient) -> None:
    """Nothing is sent for an artwork that the catalog does not have."""
    response = client.post("/api/art/missing/send", json={"mat": None})
    assert response.status_code == 404


def test_failed_send_is_an_error_with_its_reason(settings: Settings) -> None:
    """A sender that fails never looks like one that has sent."""
    with TestClient(create_app(settings, sender=BrokenSender())) as client:
        wait_for_initial_scan(client)
        response = client.post(f"/api/art/{first_id(client)}/send", json={"mat": None})
    assert response.status_code == 502
    assert response.json()["detail"] == "The Frame does not answer."


def test_mats_that_are_not_known_are_an_error_with_its_reason(
    settings: Settings,
) -> None:
    """Neither the mats nor a send with one can be answered."""
    with TestClient(create_app(settings, sender=UnknownSender())) as client:
        wait_for_initial_scan(client)
        mat = {"type": "shadowbox", "color": "navy"}
        url = f"/api/art/{first_id(client)}/send"
        for response in (
            client.get("/api/sender"),
            client.post(url, json={"mat": mat}),
        ):
            assert response.status_code == 502
            assert response.json()["detail"] == "The Frame does not answer."
