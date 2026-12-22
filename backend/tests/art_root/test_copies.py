"""The sidecar files of identical pictures, and the places that their artwork tells."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from support.client import ClientFactory, rescan
from support.copies import copy_to
from support.edit_requests import SUNSET, detail

NESTED = "Albums/Nested/Evening.jpg"
ZOO = "Zoo/Lion.jpg"


def describe(art_root: Path, picture: str, **fields: object) -> None:
    sidecar = (art_root / picture).with_suffix(".json")
    sidecar.write_text(json.dumps(fields), encoding="utf-8")


def test_each_sidecar_fills_in_what_the_ones_before_it_lack(
    art_root: Path, client_factory: ClientFactory
) -> None:
    """In the order of the wall, for an artwork that is new."""
    copy_to(art_root, SUNSET, NESTED, ZOO)
    describe(art_root, SUNSET, artist="First", tags=[])
    describe(art_root, NESTED, artist="Second", year=1901, tags=["sea"])
    describe(art_root, ZOO, title="Lions", year=1999, tags=["land"], collections=["Z"])

    with client_factory() as client:
        found = detail(client)

    assert (found["title"], found["artist"], found["year"]) == ("Lions", "First", 1901)
    assert (found["tags"], found["collections"]) == (["sea"], ["Z"])


def test_the_sidecar_of_a_copy_that_is_added_later_is_not_read(
    client: TestClient, art_root: Path
) -> None:
    before = detail(client)
    copy_to(art_root, SUNSET, "A/First.jpg")
    describe(art_root, "A/First.jpg", title="Another", artist="Somebody")

    rescan(client)

    after = client.get(f"/api/art/{before['id']}").json()
    assert after["relative_path"] == "A/First.jpg"
    assert (after["title"], after["artist"]) == (before["title"], None)


def test_an_artwork_tells_every_place_of_its_file(
    client: TestClient, art_root: Path
) -> None:
    """In the order of the wall, and after them those that are missing. The wall
    itself does not tell that there are any."""
    copy_to(art_root, SUNSET, NESTED, ZOO, "A/First.jpg")
    rescan(client)
    (art_root / "A" / "First.jpg").unlink()
    page = rescan(client)

    assert detail(client)["places"] == [
        {
            "relative_path": SUNSET,
            "folder": "Albums",
            "filename": "Sunset_One.jpg",
            "missing": False,
        },
        {
            "relative_path": NESTED,
            "folder": "Albums/Nested",
            "filename": "Evening.jpg",
            "missing": False,
        },
        {
            "relative_path": ZOO,
            "folder": "Zoo",
            "filename": "Lion.jpg",
            "missing": False,
        },
        {
            "relative_path": "A/First.jpg",
            "folder": "A",
            "filename": "First.jpg",
            "missing": True,
        },
    ]
    assert all("places" not in one for one in page["items"])
