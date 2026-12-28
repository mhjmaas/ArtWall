"""The details of a picture to add: what the form starts with, and what is saved."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.core.codes import ToldCode, told
from artwall.core.config import Settings
from support.client import ClientFactory, rescan
from support.edit_requests import detail
from support.edit_requests import save as save_edit
from support.fake_source import Museum
from support.file_name_requests import switch
from support.files import file_snapshot
from support.list_requests import add, remove, rename
from support.lookup_requests import find_bedroom
from support.pictures_to_add import described, name_for, picture, save, saved, sent
from support.told_codes import refused_fields
from support.work_texts import titled

USER = {"type": "user"}
FILE = {"type": "file"}
NOTHING = {"title": None, "artist": None, "year": None, "tags": []}
KISS = "Klimt, Gustav - The Kiss (1908).jpg"
ALL_FOUR = {
    "artist": "Anna Vos",
    "year": 1931,
    "style": "Impressionism",
    "description": "A lighthouse.",
}


def test_the_form_starts_with_what_the_picture_tells(client: TestClient) -> None:
    """But not with the date of a photo."""
    rename(client, "tags", "boats", "Ships")
    content = described("At Sea", "Ada Painter", "boats;Sea")
    assert sent(client, content)["details"] == {
        "title": "At Sea",
        "artist": "Ada Painter",
        "year": None,
        "tags": ["Ships", "Sea"],
    }
    assert sent(client, picture())["details"] == NOTHING


def test_a_tag_that_the_user_removed_from_the_list_is_left_out(
    client: TestClient,
) -> None:
    add(client, "tags", "Sea")
    remove(client, "tags", "Sea")
    assert sent(client, described(None))["details"]["tags"] == ["boats"]


def test_the_name_on_the_device_tells_too_when_names_are_read(
    client: TestClient,
) -> None:
    assert sent(client, picture(), KISS)["details"] == NOTHING
    switch(client, True)
    told = sent(client, picture(), KISS)["details"]
    assert told == {
        "title": "The Kiss",
        "artist": "Gustav Klimt",
        "year": 1908,
        "tags": [],
    }
    # What the picture tells goes first.
    told = sent(client, described("Lovers"), KISS)["details"]
    assert (told["title"], told["artist"], told["year"]) == (
        "Lovers",
        "Gustav Klimt",
        1908,
    )


def test_a_colon_in_the_name_on_the_device_is_no_dash(client: TestClient) -> None:
    switch(client, True)
    assert sent(client, picture(), "Nocturne: Blue.jpg")["details"] == NOTHING


def test_what_was_typed_changed_or_cleared_is_the_users(client: TestClient) -> None:
    id = sent(client, described("At Sea", "Ada Painter"))["id"]
    work = saved(
        client,
        id,
        title=" At  the Sea ",
        artist=None,
        year=1931,
        tags=["Sea", "dusk"],
        collections=["Mine"],
    )["artwork"]
    assert (work["title"], work["artist"], work["year"]) == ("At the Sea", None, 1931)
    origins = work["origins"]
    assert {name: origins[name] for name in ("title", "artist", "year", "kind")} == {
        "title": USER,
        "artist": USER,
        "year": USER,
        "kind": USER,
    }
    assert origins["style"] is None
    assert origins["description"] is None
    assert work["tags"] == ["Sea", "dusk"]
    assert origins["tags"] == {"Sea": FILE, "dusk": USER}
    assert work["removed_tags"] == ["boats"]
    assert origins["collections"] == {"Mine": USER}


@pytest.mark.parametrize("sends", [{}, {"title": "At  Sea", "artist": "Ada Painter"}])
def test_what_was_left_or_typed_the_same_is_the_files(
    client: TestClient, sends: dict[str, Any]
) -> None:
    id = sent(client, described("At Sea", "Ada Painter"))["id"]
    work = saved(client, id, **sends)["artwork"]
    assert (work["title"], work["artist"], work["year"]) == (
        "At Sea",
        "Ada Painter",
        None,
    )
    origins = work["origins"]
    assert (origins["title"], origins["artist"], origins["year"]) == (FILE, FILE, None)
    assert work["filename"] == "Ada Painter - At Sea.jpg"


def test_without_a_title_it_is_called_after_its_file(client: TestClient) -> None:
    left = saved(client, sent(client, picture(), "Old_Harbor.jpg")["id"], title="")
    assert left["artwork"]["title"] == "Old Harbor"
    assert left["artwork"]["origins"]["title"] == FILE
    id = sent(client, described("At Sea"), "New_Harbor.jpg")["id"]
    cleared = saved(client, id, title="")["artwork"]
    assert cleared["title"] == "New Harbor"
    assert cleared["origins"]["title"] == USER
    # Also when the title that was typed is the name of the file.
    typed = saved(client, sent(client, picture(), "Dusk.jpg")["id"], title="Dusk")
    assert typed["artwork"]["origins"]["title"] == USER


def test_what_a_user_types_is_in_the_language_of_the_form(client: TestClient) -> None:
    """What the picture told is in one that nobody knows, and stays below it."""
    id = sent(client, described("At Sea", "Ada Painter"))["id"]
    typed = {"title": "Op zee", "description": "Een vuurtoren.", "language": "nl"}

    work = saved(client, id, **typed)["artwork"]

    assert (work["title"], work["description"]) == ("Op zee", "Een vuurtoren.")
    path = work["relative_path"]
    assert titled(client, path) == {"nl": "Op zee", "und": "At Sea"}
    assert work["texts"]["description"]["language"] == "nl"


def test_the_file_is_named_in_the_language_of_the_form_for_good(
    client: TestClient,
) -> None:
    id = sent(client, described("At Sea", "Ada Painter"))["id"]
    work = saved(client, id, title="Op zee", language="nl")["artwork"]
    assert work["filename"] == "Ada Painter - Op zee.jpg"
    save_edit(client, {"title": "At the sea"}, work["relative_path"])
    assert detail(client, work["relative_path"])["title"] == "At the sea"


def test_reading_names_later_can_still_give_an_empty_title(client: TestClient) -> None:
    empty = saved(client, sent(client, picture(), KISS)["id"], title="", artist=None)
    switch(client, True)
    work = client.get(f"/api/art/{empty['artwork']['id']}").json()
    assert (work["title"], work["artist"]) == ("The Kiss", "Gustav Klimt")


def test_a_value_has_the_source_that_really_told_it(
    client: TestClient, museum: Museum
) -> None:
    found = find_bedroom(client, museum)
    reference = found["reference"]
    id = sent(client, picture())["id"]
    work = saved(
        client,
        id,
        title="The Bedroom",
        artist="Somebody Else",
        year=1889,
        style=found["style"],
        tags=["beds", "mine"],
        found={
            "title": reference,
            "artist": reference,
            "year": "never-found",
            "style": reference,
            "tags": {"beds": reference, "mine": reference},
        },
    )["artwork"]
    source = work["origins"]["title"]
    assert (source["type"], source["name"]) == ("source", "Museum")
    assert work["origins"]["style"] == source
    assert work["origins"]["artist"] == USER
    assert work["origins"]["year"] == USER
    assert work["origins"]["tags"] == {"beds": source, "mine": USER}


@pytest.mark.parametrize(
    ("details", "field", "problem"),
    [
        ({"year": 3000}, "year", told("year-not-accepted", first=1, last=2100)),
        ({"title": "x" * 501}, "title", told("text-too-long", most=500)),
        ({"style": "Doodles"}, "style", told("style-not-in-list")),
        ({"tags": ["x" * 101]}, "tags", told("name-too-long", most=100)),
    ],
)
def test_nothing_is_added_when_a_field_is_not_right(
    client: TestClient,
    settings: Settings,
    details: dict[str, Any],
    field: str,
    problem: ToldCode,
) -> None:
    before = file_snapshot(settings.art_root)
    id = sent(client, picture())["id"]
    answer = save(client, id, **details)
    assert refused_fields(answer) == {field: problem}
    assert file_snapshot(settings.art_root) == before
    assert client.get("/api/art").json()["total"] == 3
    saved(client, id)


def test_what_the_picture_told_may_be_anything(client: TestClient) -> None:
    """As after a scan. Only what the user changes is checked."""
    id = sent(client, described("x" * 600, None, "y" * 150))["id"]
    work = saved(client, id, title="x" * 600, tags=["y" * 150, "new"])["artwork"]
    assert work["title"] == "x" * 600
    assert work["origins"]["title"] == FILE
    assert work["tags"] == ["y" * 150, "new"]


def test_new_names_go_in_the_lists_as_they_have_them(client: TestClient) -> None:
    add(client, "collections", "Top 10")
    id = sent(client, described(None, tags="Fresh"))["id"]
    work = saved(client, id, tags=["Fresh", "Quiet"], collections=["top 10"])
    assert work["artwork"]["collections"] == ["Top 10"]
    tags = {one["name"]: one for one in client.get("/api/lists").json()["tags"]}
    assert tags["Fresh"]["from_files"] is True
    assert tags["Quiet"]["from_files"] is False


@pytest.mark.parametrize("missing", [None, *ALL_FOUR])
def test_only_all_four_details_count_as_checking(
    client: TestClient, missing: str | None
) -> None:
    queue = client.app.state.catalog.queue  # type: ignore[attr-defined]
    client.put("/api/folders/mark", json={"folder": "", "kind": "art"})
    queue.start_run()
    details = {name: value for name, value in ALL_FOUR.items() if name != missing}
    answer = saved(client, sent(client, picture())["id"], kind=None, **details)
    work = answer["artwork"]
    waiting = [one.artwork_id for one in queue.take(10)]
    if missing is None:
        assert work["curation_status"] == "checked-by-you"
        assert answer["waits"] is False
        assert work["id"] not in waiting
    else:
        assert work["curation_status"] == "waiting"
        assert answer["waits"] is True
        assert work["id"] in waiting


def test_details_from_the_picture_count_as_filled_in(client: TestClient) -> None:
    details = {name: ALL_FOUR[name] for name in ("year", "style", "description")}
    id = sent(client, described(None, "Ada Painter"))["id"]
    work = saved(client, id, kind="other", **details)["artwork"]
    assert work["curation_status"] == "checked-by-you"


def test_the_name_follows_what_is_typed(client: TestClient) -> None:
    id = sent(client, picture(), "IMG_1.jpg")["id"]
    typed = {"title": "Nocturne: Blue", "artist": "Anna Vos", "year": "1931"}
    name = "Anna Vos - Nocturne - Blue (1931).jpg"
    assert name_for(client, id, **typed) == {"name": name, "numbered": False}
    assert name_for(client, id, None, **typed)["name"] == name
    for year in ("", "3000", "soon"):
        told = name_for(client, id, **{**typed, "year": year})
        assert told["name"] == "Anna Vos - Nocturne - Blue.jpg"
    assert name_for(client, id, **{**typed, "artist": " "})["name"] == "IMG_1.jpg"
    work = saved(client, id, title="Nocturne: Blue", artist="Anna Vos", year=1931)
    assert work["artwork"]["filename"] == name
    assert work["artwork"]["title"] == "Nocturne: Blue"
    other = sent(client, picture())["id"]
    numbered = "Anna Vos - Nocturne - Blue (1931) (2).jpg"
    assert name_for(client, other, **typed) == {"name": numbered, "numbered": True}


def test_the_name_starts_with_what_the_picture_tells(client: TestClient) -> None:
    id = sent(client, described("At Sea", "Ada Painter"))["id"]
    assert name_for(client, id)["name"] == "Ada Painter - At Sea.jpg"
    assert name_for(client, id, title="")["name"] == "Harbor.jpg"


def test_a_year_that_was_left_empty_stays_empty(client_factory: ClientFactory) -> None:
    """Whatever the photo, or the name that the file got, tells."""
    with client_factory() as client:
        switch(client, True)
        id = sent(client, described("At Sea"))["id"]
        work = saved(client, id, title="Album (1999)", artist="Anna Vos")["artwork"]
        assert work["filename"] == "Anna Vos - Album (1999).jpg"
        assert work["year"] is None
        rescan(client)
        assert client.get(f"/api/art/{work['id']}").json() == work
    with client_factory() as client:
        assert client.get(f"/api/art/{work['id']}").json() == work
