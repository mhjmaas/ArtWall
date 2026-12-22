"""Art that is in several folders waits for the Curator once."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from support.client import rescan
from support.copies import copy_to
from support.curating import details, matching_each
from support.curator_runs import artwork_id
from support.edit_requests import detail
from support.files import make_image
from support.queue_requests import ask, queue_status, queue_until
from support.scripted_model import Script

SIGNAC = "By Artist/Signac/Paul Signac - La Rochelle.jpg"
WELLE = "Seascapes/Die Welle.jpg"


def test_art_with_copies_is_queued_and_curated_once(
    client: TestClient, scripts: list[Script], art_root: Path
) -> None:
    """Also when a copy is added after that."""
    copy_to(art_root, SIGNAC, "Seascapes/Harbour.jpg", "Seascapes/Towers.jpg")
    rescan(client)
    scripts.extend(matching_each("La Rochelle") for _ in range(3))

    assert ask(client, "start")["of"] == 3
    done = queue_until(client, lambda status: status["state"] == "done")
    assert done["counts"]["curated"] == 3

    copy_to(art_root, SIGNAC, "By Artist/Another.jpg")
    rescan(client)
    after = queue_status(client)
    assert (after["state"], after["counts"]["waiting"]) == ("done", 0)
    assert detail(client, "By Artist/Another.jpg")["title"] == "La Rochelle"


def test_a_copy_that_changes_waits_when_the_original_did(
    client: TestClient, art_root: Path
) -> None:
    """And not when that was curated or did not wait."""
    copy_to(art_root, WELLE, "Seascapes/Wave.jpg")
    copy_to(art_root, SIGNAC, "Seascapes/Harbour.jpg")
    rescan(client)
    ask(client, "pause")
    ask(client, "start")
    checked = artwork_id(client, "Paul Signac - La Rochelle.jpg")
    client.patch(f"/api/art/{checked}", json={"title": "Mine"})
    assert queue_status(client)["counts"]["waiting"] == 2

    make_image(art_root / "Seascapes" / "Wave.jpg", (200, 220, 10))
    make_image(art_root / "Seascapes" / "Harbour.jpg", (10, 220, 10))
    rescan(client)

    assert queue_status(client)["counts"]["waiting"] == 3
    for name, status in (("Wave.jpg", "waiting"), ("Harbour.jpg", "checked-by-you")):
        assert details(client, artwork_id(client, name))["curation_status"] == status
