"""What the user sees of a work of art, but the Curator never gets: what the names of
files outside art folders tell."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import CURATOR, FILE, Origin
from artwall.artworks.texts import Text
from artwall.curator.curator import Curator
from artwall.curator.task import Ways
from support.client import rescan
from support.copies import copy_to, missing
from support.curator_runs import artwork_id, mark_folders
from support.edit_requests import detail, save
from support.file_name_requests import switch
from support.files import make_image
from support.tool_answers import answers
from support.work_texts import give_texts, titled

BEACH = "Downloads/Anna Secret - Private Beach (2020).png"
SCAN = "Seascapes/IMG_1.png"
GARDEN = "Seascapes/Paul Klee - Garden (1901).png"
HOME = "A unsorted/Us at home.png"


def hang_beach(client: TestClient, art_root: Path, *others: str) -> str:
    """Hang a picture in an unmarked folder, whose name tells the details that the user
    sees, and in others. Return its ID."""
    make_image(art_root / BEACH, (240, 200, 10))
    copy_to(art_root, BEACH, *others)
    rescan(client)
    switch(client, True)
    work = detail(client, BEACH)
    seen = (work["title"], work["artist"], work["year"], work["kind"])
    assert seen == ("Private Beach", "Anna Secret", 2020, "art")
    return str(work["id"])


def told_about(curator: Curator, work: str) -> list[Any]:
    """Return what every tool that reads the art tells."""
    return answers(
        curator,
        [
            ("look_through_art_folders", {}),
            ("find_art", {}),
            ("read_artwork", {"id": work}),
            ("look_at_picture", {"of": work}),
        ],
        ways=Ways(code=False, pictures=True),
    )


def details_in(told: dict[str, Any]) -> tuple[str | None, str | None, int | None]:
    return told["title"], told["artist"], told["year"]


def finds(curator: Curator, **filters: Any) -> int:
    """Return how many works the Curator finds."""
    [found] = answers(curator, [("find_art", filters)])
    total: int = found["total"]
    return total


@pytest.mark.parametrize("change", ["none", "rename", "delete"])
def test_it_gets_no_details_from_a_name_outside_the_art_folders(
    client: TestClient, curator: Curator, art_root: Path, change: str
) -> None:
    """Also when the file that told them has another name since, or is gone."""
    work = hang_beach(client, art_root, SCAN)
    if change == "rename":
        (art_root / BEACH).rename(art_root / "Downloads" / "Other.png")
    elif change == "delete":
        (art_root / BEACH).unlink()
    rescan(client)

    told = told_about(curator, work)

    text = json.dumps(told)
    for word in ("Anna", "Secret", "Private", "Beach", "2020", "Downloads", "Other."):
        assert word not in text
    [found] = [one for one in told[1]["works"] if one["id"] == work]
    assert details_in(found) == details_in(told[2]) == ("IMG 1", None, None)
    assert told[2]["origins"]["artist"] is None


def test_no_other_title_of_the_work_has_the_hidden_name_below_it(
    client: TestClient, art_root: Path
) -> None:
    work = hang_beach(client, art_root, SCAN)
    save(client, {"title": "Bathers", "artist": None}, BEACH)
    assert titled(client, BEACH) == {"en": "Bathers", "und": "Private Beach"}

    known = client.app.state.catalog.curators_art.find(work)  # type: ignore[attr-defined]

    titles = {language: one.text for language, one in known.texts["title"].items()}
    assert titles == {"en": "Bathers", "und": "IMG 1"}


@pytest.mark.parametrize("is_apart", [False, True])
def test_neither_does_a_language_or_a_translation_of_the_hidden_name(
    client: TestClient, art_root: Path, is_apart: bool
) -> None:
    """The Curator told and made them while it still knew the name."""
    work = hang_beach(client, art_root, SCAN)
    made = {"en": Text("Private Beach at Sea", CURATOR, made_from="de")}
    title = {"de": Text("Private Beach", FILE), **made}
    if is_apart:
        source = Origin("source", "Museum", "https://museum.example/1")
        title = {"de": Text("Bathers", source), **made}
        give_texts(client, "file-title", BEACH, de=Text("Private Beach", FILE))
    give_texts(client, "title", BEACH, **title)

    known = client.app.state.catalog.curators_art.find(work)  # type: ignore[attr-defined]

    assert "Private Beach" not in str(known)
    assert known.title == ("Bathers" if is_apart else "IMG 1")


def test_it_gets_what_the_names_in_art_folders_tell_instead(
    client: TestClient, curator: Curator, art_root: Path
) -> None:
    work = hang_beach(client, art_root, GARDEN)

    told = told_about(curator, work)

    assert details_in(told[2]) == ("Garden", "Paul Klee", 1901)
    assert "Anna" not in json.dumps(told)
    assert finds(curator, words="garden klee") == 1
    assert finds(curator, artists=["Paul Klee"], years=["1900s"]) == 1


def test_an_artist_that_it_gets_instead_is_known_as_read_from_that_name(
    client: TestClient, curator: Curator, art_root: Path
) -> None:
    """So that it counts as the artist that a file name tells, and not as one that
    somebody told."""
    work = hang_beach(client, art_root, GARDEN)

    known = curator.library.catalog.curators_art.find(work)

    assert known is not None
    assert known.artist == "Paul Klee"
    assert dict(known.names_read) == dict.fromkeys(("title", "artist", "year"), GARDEN)


def test_it_keeps_details_from_an_art_folder_when_the_file_gets_another_name(
    client: TestClient, curator: Curator, art_root: Path
) -> None:
    make_image(art_root / GARDEN, (240, 200, 10))
    rescan(client)
    switch(client, True)
    (art_root / GARDEN).rename(art_root / SCAN)
    rescan(client)

    read = told_about(curator, artwork_id(client, "IMG_1.png"))[2]

    assert details_in(read) == ("Garden", "Paul Klee", 1901)


def test_its_searches_do_not_confirm_hidden_names(
    client: TestClient, curator: Curator, art_root: Path
) -> None:
    """Nor do those of the user that it can choose as a collection."""
    hang_beach(client, art_root, SCAN)
    for name, filters in (
        ("Mine", {"folders": ["Downloads"]}),
        ("Words", {"query": "beach"}),
    ):
        made = client.post("/api/saved-searches", json={"name": name, **filters})
        assert made.is_success, made.text

    for filters in (
        {"folders": ["Downloads"]},
        {"words": "downloads"},
        {"words": "private beach"},
        {"artists": ["Anna Secret"]},
        {"years": ["1950 and later"]},
        {"collections": ["saved-search:Mine"]},
        {"collections": ["saved-search:Words"]},
    ):
        assert finds(curator, **filters) == 0, filters
    assert finds(curator, words="img", artists=["Artist unknown"]) == 1
    assert finds(curator, folders=["Seascapes"], years=["Year unknown"]) == 2


def test_art_without_a_present_file_in_an_art_folder_has_no_name(
    client: TestClient, curator: Curator, art_root: Path
) -> None:
    """Neither that of the file that is there, nor that of the missing one."""
    make_image(art_root / HOME, (240, 200, 10))
    copy_to(art_root, HOME, "Seascapes/Gone.png")
    rescan(client)
    (art_root / "Seascapes" / "Gone.png").unlink()
    rescan(client)
    work = detail(client, HOME)
    assert (work["kind"], work["title"], missing(client)) == (
        "art",
        "Us at home",
        (0, 1),
    )

    told = told_about(curator, work["id"])

    text = json.dumps(told)
    for word in ("unsorted", "home", "Gone"):
        assert word not in text
    read = told[2]
    assert "file" not in read and "folder" not in read
    assert read["title"] is None
    assert finds(curator, words="home") == finds(curator, folders=["A unsorted"]) == 0

    # The user can decide that it is art, wherever it is.
    client.patch(f"/api/art/{work['id']}", json={"kind": "art"})
    read = told_about(curator, work["id"])[2]
    assert (read["title"], read["file"]) == ("Us at home", "Us at home.png")
    assert finds(curator, folders=["A unsorted"]) == 1


def test_a_folder_that_is_marked_as_art_tells_its_names_from_then_on(
    client: TestClient, curator: Curator, art_root: Path
) -> None:
    work = hang_beach(client, art_root, SCAN)

    mark_folders(client, {"Downloads": "art"})

    read = told_about(curator, work)[2]
    assert details_in(read) == ("Private Beach", "Anna Secret", 2020)
    assert finds(curator, words="downloads anna") == 1
