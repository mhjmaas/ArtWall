"""Renaming, combining, and removing names of the lists, through the API."""

from __future__ import annotations

import shutil
from pathlib import Path

from fastapi.testclient import TestClient

from artwall.core.codes import told
from support.client import ClientFactory, rescan
from support.edit_requests import USER, detail, save
from support.files import describe_sunset, make_image
from support.list_requests import (
    add,
    change,
    entry,
    lists,
    names,
    remove,
    rename,
    saved_search,
    search,
)

BLUE_RAY = "Albums/Nested/Blue-Ray.png"
DAWN = "Albums/Dawn.jpg"


def total(client: TestClient, **filters: str) -> int:
    count: int = client.get("/api/art", params=filters).json()["total"]
    return count


def test_renaming_changes_every_artwork_and_saved_search(client: TestClient) -> None:
    """What the entry says, its switch, and the origins of the names stay."""
    save(client, {"tags": ["evening", "oil"], "style": "Realism"})
    save(client, {"tags": ["Evening"], "collections": ["Quiet"]}, BLUE_RAY)
    save(client, {"tags": []}, DAWN)
    change(client, "tags", name="evening", curator_may_use=False)
    search(client, "Dusk", tags=["EVENING", "oil"], collections=["sidecar:Quiet"])

    found = rename(client, "tags", "evening", "Dusk")
    rename(client, "styles", "realism", "Social Realism")
    found = rename(client, "collections", "Quiet", "Quiet Evenings")

    dusk = entry(found, "tags", "Dusk")
    assert (dusk["count"], dusk["searches"], dusk["curator_may_use"]) == (2, 1, False)
    assert dusk["description"].startswith("Dusk or sunset")
    assert "evening" not in names(found, "tags")
    sunset = detail(client)
    assert sunset["tags"] == ["Dusk", "oil"]
    assert sunset["origins"]["tags"] == {"Dusk": USER, "oil": USER}
    assert sunset["style"] == "Social Realism"
    assert detail(client, BLUE_RAY)["collections"] == ["Quiet Evenings"]
    assert saved_search(client, "Dusk")["tags"] == ["Dusk", "oil"]
    assert saved_search(client, "Dusk")["collections"] == ["sidecar:Quiet Evenings"]
    assert total(client, tag="dusk") == 2
    assert total(client, style="Social Realism") == 1
    assert total(client, collection="saved-search:Dusk") == 1


def test_a_name_can_be_spelled_anew(client: TestClient) -> None:
    save(client, {"tags": ["evening"]})

    found = rename(client, "tags", "evening", "EVENING")

    assert names(found, "tags").count("EVENING") == 1
    assert detail(client)["tags"] == ["EVENING"]


def test_renaming_to_a_name_that_exists_asks_to_combine_them(
    client: TestClient,
) -> None:
    """The entry that stays keeps what it says, and each artwork has it once."""
    save(client, {"tags": ["evening", "night"]})
    save(client, {"tags": ["evening"]}, BLUE_RAY)
    search(client, "Late", tags=["evening"])

    response = client.post(
        "/api/lists/tags/rename", json={"name": "evening", "to": " NIGHT"}
    )
    assert response.status_code == 409
    assert response.json()["detail"] == told("tag-exists", name="night")
    assert detail(client)["tags"] == ["evening", "night"]

    found = rename(client, "tags", "evening", "NIGHT", combine=True)

    night = entry(found, "tags", "night")
    assert (night["count"], night["searches"]) == (2, 1)
    assert night["description"].startswith("After dark")
    assert "evening" not in names(found, "tags")
    assert detail(client)["tags"] == ["night"]
    assert detail(client, BLUE_RAY)["tags"] == ["night"]
    assert saved_search(client, "Late")["tags"] == ["night"]


def test_removing_takes_it_off_every_artwork_and_saved_search(
    client: TestClient,
) -> None:
    """A style that goes can be chosen again, by the Curator too."""
    save(client, {"tags": ["evening", "oil"], "style": "Realism"})
    save(client, {"collections": ["Quiet"]}, BLUE_RAY)
    search(client, "Late", tags=["evening", "oil"], styles=["Realism"])
    search(client, "Calm", collections=["sidecar:Quiet"])

    remove(client, "tags", "EVENING")
    remove(client, "styles", "Realism")
    found = remove(client, "collections", "quiet")

    assert "evening" not in names(found, "tags")
    assert "Realism" not in names(found, "styles")
    assert found["collections"] == []
    sunset = detail(client)
    assert (sunset["tags"], sunset["style"]) == (["oil"], None)
    assert sunset["origins"]["style"] is None
    assert detail(client, BLUE_RAY)["collections"] == []
    late = saved_search(client, "Late")
    assert (late["tags"], late["styles"]) == (["oil"], [])
    assert saved_search(client, "Calm")["collections"] == []

    response = client.delete("/api/lists/tags", params={"name": "evening"})
    assert response.status_code == 404


def hang_described(art_root: Path, name: str, color: tuple[int, int, int]) -> str:
    """Add a picture with the same sidecar as the Sunset, and return its path."""
    picture = art_root / "Albums" / f"{name}.jpg"
    make_image(picture, color)
    shutil.copy(art_root / "Albums" / "Sunset_One.json", picture.with_suffix(".json"))
    return f"Albums/{name}.jpg"


def test_newly_scanned_files_follow_renames_combinations_and_removals(
    client_factory: ClientFactory, art_root: Path
) -> None:
    """Until a user adds a removed name again."""
    describe_sunset(
        art_root, tags=["evening", "night", "Guest picks"], collections=["Quiet"]
    )
    with client_factory() as client:
        rename(client, "tags", "evening", "Dusk")
        rename(client, "tags", "night", "Dusk", combine=True)
        remove(client, "tags", "guest picks")
        rename(client, "collections", "Quiet", "Calm")
        rename(client, "collections", "Calm", "Calm Evenings")

        later = hang_described(art_root, "Later", (10, 200, 30))
        rescan(client)
        assert detail(client, later)["tags"] == ["Dusk"]
        assert detail(client, later)["collections"] == ["Calm Evenings"]
        found = lists(client)
        assert {"evening", "night", "Guest picks"}.isdisjoint(names(found, "tags"))
        assert entry(found, "tags", "Dusk")["count"] == 2

        add(client, "tags", "Guest Picks")
        again = hang_described(art_root, "Again", (200, 10, 30))
        rescan(client)
        assert detail(client, again)["tags"] == ["Dusk", "Guest Picks"]
        assert entry(lists(client), "tags", "Guest Picks")["from_files"] is False
