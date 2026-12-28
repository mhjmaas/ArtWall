"""What scans do with the mark of a match that no picture confirmed: it belongs to the
details of the work, and goes where they go."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.saving.curation import Curation
from support.client import rescan
from support.copies import copy_to
from support.edit_requests import BLUE_RAY, detail
from support.files import make_image

COPY = "Zoo/Blue-Ray.png"


@pytest.fixture
def marked(client: TestClient, art_root: Path) -> str:
    """The ID of a work whose match is not confirmed, with a copy."""
    copy_to(art_root, BLUE_RAY, COPY)
    rescan(client)
    for folder in ("Albums", "Zoo"):
        mark = {"folder": folder, "kind": "art"}
        assert client.put("/api/folders/mark", json=mark).status_code == 200
    artwork_id: str = detail(client, BLUE_RAY)["id"]
    found = Curation("curated", "Found it.", match_not_confirmed=True)
    client.app.state.catalog.save_curation(artwork_id, found)  # type: ignore[attr-defined]
    return artwork_id


def test_a_changed_copy_takes_the_mark_along_with_the_details(
    client: TestClient, art_root: Path, marked: str
) -> None:
    make_image(art_root / COPY, (1, 2, 3))
    rescan(client)

    assert detail(client, COPY)["id"] != marked
    for path in (BLUE_RAY, COPY):
        assert detail(client, path)["match_not_confirmed"] is True


@pytest.mark.parametrize("waiting", [False, True])
def test_a_missing_work_returns_with_the_mark(
    client: TestClient, art_root: Path, marked: str, waiting: bool
) -> None:
    if waiting:
        client.app.state.catalog.queue.add([marked], "first")  # type: ignore[attr-defined]
    (art_root / COPY).unlink()
    away = art_root.with_name("away.png")
    (art_root / BLUE_RAY).rename(away)
    rescan(client)
    gone = client.get("/api/art", params={"status": "match-not-confirmed"}).json()
    assert gone["total"] == 0

    away.rename(art_root / BLUE_RAY)
    rescan(client)

    work = detail(client, BLUE_RAY)
    assert (work["curation_status"], work["match_not_confirmed"]) == ("curated", True)
