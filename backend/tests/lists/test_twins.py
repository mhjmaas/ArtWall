"""Two entries of a list that show the same name, because a translation of one is the name
of the other."""

from __future__ import annotations

import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from support.client import rescan
from support.edit_requests import detail, save
from support.files import make_image
from support.language_requests import speak
from support.list_requests import (
    add,
    by_curator,
    curate,
    lists,
    names,
    rename,
    saved_search,
    search,
    total,
)

SUNSET, DAWN = "Albums/Sunset_One.jpg", "Albums/Dawn.jpg"
BLUE_RAY = "Albums/Nested/Blue-Ray.png"


@pytest.fixture
def twins(client: TestClient) -> TestClient:
    """Two tags that are both "haven" in Dutch: a user's own was called so before, and
    the starter entry got that name later."""
    rename(client, "tags", "harbour", "dock")
    speak(client, "nl")
    rename(client, "tags", "haven", "kade")
    add(client, "tags", "haven")
    speak(client, "en")
    rename(client, "tags", "haven", "Our harbour")
    save(client, {"tags": ["dock"]})
    save(client, {"tags": ["Our harbour"]}, DAWN)
    save(client, {"tags": ["dock", "Our harbour"]}, BLUE_RAY)
    search(client, "Docks", tags=["dock"])
    search(client, "Ours", tags=["Our harbour"])
    path = client.app.state.settings.data_dir / "catalog.sqlite3"  # type: ignore
    with closing(sqlite3.connect(path)) as connection:
        # What only a translation can do.
        connection.execute(
            "UPDATE entry_texts SET text = 'haven', name_key = 'haven'"
            " WHERE text = 'kade'"
        )
        connection.commit()
    return client


def test_two_entries_of_one_name_never_change_places(
    twins: TestClient, art_root: Path
) -> None:
    """Whatever happens to a work, or to a saved search, while both have one name."""
    client = twins
    speak(client, "nl")
    assert names(lists(client), "tags").count("haven") == 2
    assert [detail(client, path)["tags"] for path in (SUNSET, DAWN, BLUE_RAY)] == [
        ["haven"]
    ] * 3
    for path in (SUNSET, DAWN, BLUE_RAY):
        save(client, {"title": "Aan het water", "tags": ["haven", "winter"]}, path)
    curate(client, DAWN, tags=by_curator("snow"))
    # Away and back, and a file that changes.
    away = art_root / DAWN
    shutil.move(away, art_root.parent / "Dawn.jpg")
    rescan(client)
    shutil.move(art_root.parent / "Dawn.jpg", away)
    make_image(art_root / SUNSET, (4, 5, 6))
    rescan(client)
    for name in ("Docks", "Ours"):
        kept = {**saved_search(client, name), "query": "water"}
        response = client.put(f"/api/saved-searches/{name}", json=kept)
        assert response.status_code == 200, response.text
    finds = {
        name: total(client, collection=f"saved-search:{name}")
        for name in ("Docks", "Ours")
    }
    assert finds == {"Docks": 2, "Ours": 2}

    speak(client, "en")

    assert detail(client)["tags"] == ["dock", "winter"]
    assert detail(client, DAWN)["tags"] == ["Our harbour", "winter", "snow"]
    assert detail(client, BLUE_RAY)["tags"] == ["dock", "Our harbour", "winter"]
    assert saved_search(client, "Ours")["tags"] == ["Our harbour"]
    assert saved_search(client, "Docks")["tags"] == ["dock"]


def test_a_work_can_lose_two_entries_of_one_name_and_get_its_own_back(
    twins: TestClient,
) -> None:
    client = twins
    speak(client, "nl")
    save(client, {"tags": ["winter"]}, BLUE_RAY)
    save(client, {"tags": []}, DAWN)
    save(client, {"tags": ["haven"]}, DAWN)

    speak(client, "en")

    assert detail(client, BLUE_RAY)["tags"] == ["winter"]
    assert sorted(detail(client, BLUE_RAY)["removed_tags"]) == ["Our harbour", "dock"]
    assert detail(client, DAWN)["tags"] == ["Our harbour"]


def test_two_entries_of_one_name_are_two_groups(twins: TestClient) -> None:
    speak(twins, "nl")
    groups = twins.get("/api/art/sections", params={"group": "tag"}).json()["sections"]
    both = [one for one in groups if one["name"] == "haven"]
    assert [one["count"] for one in both] == [2, 2]
    assert len({one["key"] for one in both}) == 2
    options = twins.get("/api/art/options").json()["tags"]
    assert [one["count"] for one in options if one["name"] == "haven"] == [2, 2]
