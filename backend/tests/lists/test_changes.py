"""Renaming, combining, and removing names of the lists, through the API."""

from __future__ import annotations

import shutil
import sqlite3
import threading
import time
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

from artwall.artworks.origins import Origin
from artwall.catalog.saving.curation import Curation
from artwall.core.codes import told
from artwall.core.config import Settings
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


def test_works_do_not_get_a_removed_entry_back(
    client: TestClient, settings: Settings
) -> None:
    """One that is added with the same name is another entry."""
    save(client, {"tags": ["evening", "oil"], "style": "Realism"})
    search(client, "Late", tags=["evening"])
    before = entry_ids(settings)

    remove(client, "tags", "evening")
    remove(client, "styles", "Realism")
    add(client, "tags", "evening")
    found = add(client, "styles", "Realism")

    after = entry_ids(settings)
    for key in (("tag", "evening"), ("style", "realism")):
        assert after[key] not in before.values()
    assert after["tag", "oil"] == before["tag", "oil"]
    assert entry(found, "tags", "evening")["count"] == 0
    assert (detail(client)["tags"], detail(client)["style"]) == (["oil"], None)
    assert saved_search(client, "Late")["tags"] == []


def entry_ids(settings: Settings) -> dict[tuple[str, str], int]:
    """Return the hidden IDs, which nothing above the catalog tells."""
    path = settings.data_dir / "catalog.sqlite3"
    with closing(sqlite3.connect(path)) as connection:
        rows = connection.execute("SELECT list_name, name_key, id FROM list_entries")
        return {(list_name, key): entry_id for list_name, key, entry_id in rows}


def test_a_tag_that_was_taken_off_stays_off(client: TestClient, art_root: Path) -> None:
    """Under its new names too, and when its entry was removed meanwhile."""
    save(client, {"tags": ["evening", "night", "oil"]})
    save(client, {"tags": ["oil"]})

    def give_all(*names: str) -> list[str]:
        """Let the Curator give it tags, and return those that it takes."""
        found = Curation(
            "curated", "Found it.", tags={name: Origin("curator") for name in names}
        )
        mark = {"folder": "Albums", "kind": "art"}
        assert client.put("/api/folders/mark", json=mark).status_code == 200
        catalog = client.app.state.catalog
        catalog.save_curation(detail(client)["id"], found)
        tags: list[str] = detail(client)["tags"]
        return tags

    rename(client, "tags", "evening", "Dusk")
    assert give_all("Dusk") == ["oil"]
    make_image(art_root / "Albums" / "Sunset_One.jpg", (1, 2, 3))
    rescan(client)
    assert detail(client)["removed_tags"] == ["Dusk", "night"]
    assert give_all("Dusk", "night") == ["oil"]

    rename(client, "tags", "night", "Dusk", combine=True)
    assert detail(client)["removed_tags"] == ["Dusk"]
    remove(client, "tags", "Dusk")
    assert detail(client)["removed_tags"] == ["Dusk"]
    add(client, "tags", "Dusk")
    assert give_all("Dusk", "snow") == ["oil", "snow"]


def test_an_entry_can_get_a_name_that_only_a_work_still_knows(
    client: TestClient,
) -> None:
    save(client, {"tags": ["Picnics", "oil"]})
    save(client, {"tags": ["oil"]})
    client.delete("/api/lists/tags/unused").raise_for_status()

    found = rename(client, "tags", "oil", "Picnics")

    assert entry(found, "tags", "Picnics")["count"] == 1
    assert detail(client)["tags"] == ["Picnics"]


def test_a_saved_search_finds_a_name_that_comes_later(client: TestClient) -> None:
    """Also when no list has it yet, or no more."""
    search(client, "Later", tags=["Picnics"], collections=["sidecar:Hall"])
    assert saved_search(client, "Later")["tags"] == ["Picnics"]
    assert "Picnics" not in names(lists(client), "tags")
    assert total(client, collection="saved-search:Later") == 0

    save(client, {"tags": ["picnics"], "collections": ["Hall"]})

    assert total(client, collection="saved-search:Later") == 1
    assert entry(lists(client), "tags", "picnics")["searches"] == 1
    assert saved_search(client, "Later")["collections"] == ["sidecar:Hall"]


def test_collections_that_only_differ_in_capitals_are_one(
    client_factory: ClientFactory, art_root: Path
) -> None:
    """With the spelling that most works have."""
    describe_sunset(art_root, collections=["quiet hall"])
    for number, name in enumerate(("Later", "Again")):
        hang_described(art_root, name, (10, 200, number))
        sidecar = art_root / "Albums" / f"{name}.json"
        sidecar.write_text('{"collections": ["Quiet Hall"]}', encoding="utf-8")
    with client_factory() as client:
        assert names(lists(client), "collections") == ["Quiet Hall"]
        assert detail(client)["collections"] == ["Quiet Hall"]
        assert total(client, collection="sidecar:QUIET hall") == 3
        groups = client.get(
            "/api/art/sections",
            params={"group": "collection", "collection": "sidecar:quiet hall"},
        ).json()["sections"]
        assert [(one["name"], one["count"]) for one in groups] == [("Quiet Hall", 3)]


def test_combining_with_a_tag_that_a_work_has_forgets_that_the_other_was_taken_off(
    client: TestClient,
) -> None:
    """Or the Curator could not give it again when it curates the work anew."""
    mark = {"folder": "Albums", "kind": "art"}
    assert client.put("/api/folders/mark", json=mark).status_code == 200
    save(client, {"tags": ["evening", "oil"]})
    save(client, {"tags": ["oil"]})
    curated = Curation("curated", "Found it.", tags={"night": Origin("curator")})
    client.app.state.catalog.save_curation(detail(client)["id"], curated)

    rename(client, "tags", "evening", "night", combine=True)

    assert detail(client)["removed_tags"] == []
    client.app.state.catalog.save_curation(detail(client)["id"], curated)
    assert detail(client)["tags"] == ["oil", "night"]


def test_a_saved_search_waits_for_a_change_of_the_lists(
    client: TestClient, settings: Settings
) -> None:
    """Its new names can be added by somebody else just then."""
    path = settings.data_dir / "catalog.sqlite3"
    saved = threading.Thread(target=search, args=(client, "Later"), kwargs=PICNICS)
    with closing(sqlite3.connect(path)) as other:
        other.execute("BEGIN IMMEDIATE")
        added = other.execute(
            "INSERT INTO list_entries (list_name, name_key, name, description,"
            " curator_may_use, from_files, by_user, listed)"
            " VALUES ('tag', 'picnics', 'Picnics', '', 1, 0, 1, 1)"
        ).lastrowid
        other.execute(
            "INSERT INTO entry_texts VALUES (?, 'name', 'en', 'Picnics', 'picnics',"
            """ '{"type": "user"}', NULL, 0)""",
            (added,),
        )
        saved.start()
        # It must not go on, which nothing tells.
        time.sleep(0.3)
        other.commit()
    saved.join(10)
    assert saved_search(client, "Later")["tags"] == ["Picnics"]


PICNICS = {"tags": ["picnics"]}


def test_a_collection_without_a_name_is_left_out_of_a_saved_search(
    client: TestClient,
) -> None:
    search(client, "Odd", collections=["sidecar: "])
    assert saved_search(client, "Odd")["collections"] == []
    assert client.get("/api/art/options").status_code == 200
