"""Sending an artwork that is in several files."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from support.client import rescan
from support.copies import copy_to
from support.edit_requests import SUNSET
from support.fake_frame import FakeFrame
from support.frame_requests import connect, frame_of, send, works


def test_another_copy_is_sent_when_the_first_one_cannot_be_opened(
    client: TestClient, living_room: FakeFrame, art_root: Path
) -> None:
    copy_to(art_root, SUNSET, "Zoo/Evening.jpg")
    rescan(client)
    frame_id = connect(client, living_room)
    sunset = next(one for one in works(client) if one["relative_path"] == SUNSET)
    (art_root / SUNSET).unlink()

    response = send(client, frame_id, sunset["id"])

    assert response.status_code == 200, response.text
    assert len(living_room.uploads) == 1
    assert frame_of(client, frame_id)["shows"]["id"] == sunset["id"]
