"""Public API coverage for the folder sections of the wall."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.client import ClientFactory, rescan
from support.files import make_image


def sections_of(client: TestClient) -> dict[str, Any]:
    """Return the folder sections of the current catalog snapshot."""
    response = client.get("/api/art/sections")
    assert response.status_code == 200
    payload: dict[str, Any] = response.json()
    return payload


def test_sections_list_folders_that_directly_hold_artwork(
    client: TestClient, art_root: Path
) -> None:
    """Sections come in wall order, with counts and without artwork records."""
    for name in ("Loose.png", "Style/Cubism/A.png", "Style/Cubism/B.png"):
        make_image(art_root / name, (len(name), 1, ord(name[-5])))
    page = rescan(client)

    payload = sections_of(client)

    assert payload == {
        "snapshot": page["snapshot"],
        "group": "folder",
        "sections": [
            {"key": "", "name": "", "count": 1, "language": None, "other_name": None},
            {
                "key": "Albums",
                "name": "Albums",
                "count": 2,
                "language": None,
                "other_name": None,
            },
            {
                "key": "Albums/Nested",
                "name": "Albums/Nested",
                "count": 1,
                "language": None,
                "other_name": None,
            },
            {
                "key": "Style/Cubism",
                "name": "Style/Cubism",
                "count": 2,
                "language": None,
                "other_name": None,
            },
        ],
        "renamed": {},
        "called": {},
    }


def test_each_folder_is_one_stretch_of_the_wall(
    client: TestClient, art_root: Path
) -> None:
    """Subfolders, similar names, and equal numbers never split a folder."""
    for index, name in enumerate(
        (
            "Set/A.png",
            "Set/M/Middle.png",
            "Set/Z.png",
            "Set 2/B.png",
            "Set 02/A.png",
            "Set 2/C.png",
            "Set 02/D.png",
            "Set 10/A.png",
            "Set-1/A.png",
        )
    ):
        make_image(art_root / name, (index, 9, 9))
    rescan(client)

    hung = client.get("/api/art", params={"limit": 100}).json()["items"]
    expected = [
        section["name"]
        for section in sections_of(client)["sections"]
        for _ in range(section["count"])
    ]

    assert [artwork["folder"] for artwork in hung] == expected
    folders = [section["name"] for section in sections_of(client)["sections"]]
    assert len(set(folders)) == len(folders)
    assert folders.index("Set/M") == folders.index("Set") + 1
    assert folders.index("Set 10") > folders.index("Set 2")


def test_sections_follow_each_catalog_snapshot(
    client: TestClient, art_root: Path
) -> None:
    """A published scan changes the sections and the snapshot of every batch."""
    before = sections_of(client)
    make_image(art_root / "New" / "Sea.png", (10, 20, 30))
    assert rescan(client)["snapshot"] != before["snapshot"]

    after = sections_of(client)
    new = {
        "key": "New",
        "name": "New",
        "count": 1,
        "language": None,
        "other_name": None,
    }
    assert after["sections"] == [*before["sections"], new]
    for params in ({"offset": 3}, {"q": "sea"}, {"favorite": "true"}):
        page = client.get("/api/art", params=params).json()
        assert page["snapshot"] == after["snapshot"]


def test_an_empty_library_has_no_sections(
    client_factory: ClientFactory, art_root: Path
) -> None:
    """Without artwork there is nothing to head."""
    shutil.rmtree(art_root / "Albums")
    with client_factory() as client:
        assert sections_of(client)["sections"] == []


@pytest.mark.parametrize("filters", [{}, {"q": "work"}, {"folder": "Many"}])
def test_a_batch_can_start_anywhere_and_load_both_ways(
    client: TestClient, art_root: Path, filters: dict[str, str]
) -> None:
    """Batches around a position fit together, with and without filters."""
    for index in range(60):
        make_image(art_root / "Many" / f"Work {index:02}.png", (index, 2, 2))
    rescan(client)

    def ids(**params: int | str) -> list[str]:
        page = client.get("/api/art", params={**filters, **params}).json()
        return [artwork["id"] for artwork in page["items"]]

    whole = ids(limit=100)
    middle = ids(offset=30, limit=10)
    assert middle == whole[30:40]
    assert ids(after=middle[-1], limit=10) == whole[40:50]
    assert ids(offset=20, limit=10) == whole[20:30]
