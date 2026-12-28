"""What a user changes while artwork is missing, and how the artwork follows it once it
returns."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.saving.curation import Curation, Suggested
from artwall.catalog.store import Catalog
from support.client import rescan
from support.curator_runs import mark_folders
from support.edit_requests import BLUE_RAY, detail, save
from support.file_name_requests import hang_named, named, switch
from support.files import make_image
from support.list_requests import entry, lists, names, remove, rename


@contextmanager
def lent_out(
    client: TestClient, art_root: Path, path: str, back: str | None = None
) -> Iterator[Path]:
    """Take a file or folder out of the art root for a while, and tell where it is."""
    away = art_root.with_name("away")
    (art_root / path).rename(away)
    rescan(client)
    yield away
    away.rename(art_root / (back or path))
    rescan(client)


def test_names_that_changed_in_the_lists_changed_on_missing_art_too(
    client: TestClient, art_root: Path
) -> None:
    details = {
        "style": "Cubism",
        "tags": ["Regattas", "Rowing", "Ships", "Taken off"],
        "collections": ["Quiet"],
    }
    save(client, details, BLUE_RAY)
    save(client, {"tags": ["Regattas", "Rowing", "Ships"]}, BLUE_RAY)
    with lent_out(client, art_root, BLUE_RAY):
        rename(client, "tags", "Regattas", "Sailing")
        rename(client, "tags", "Rowing", "Sailing", combine=True)
        remove(client, "tags", "Ships")
        rename(client, "collections", "Quiet", "Calm")
        remove(client, "styles", "Cubism")

    work = detail(client, BLUE_RAY)

    assert work["tags"] == ["Sailing"]
    assert work["collections"] == ["Calm"]
    assert work["style"] is None
    found = lists(client)
    assert entry(found, "tags", "Sailing")["count"] == 1
    assert not {"Regattas", "Rowing", "Ships"} & {*names(found, "tags")}
    assert "Cubism" not in names(found, "styles")


def test_names_that_were_cleaned_up_as_unused_are_back_with_the_work(
    client: TestClient, art_root: Path
) -> None:
    save(client, {"style": "Cubism", "tags": ["Regattas"]}, BLUE_RAY)
    with lent_out(client, art_root, BLUE_RAY):
        for list_name in ("styles", "tags"):
            cleaned = client.delete(f"/api/lists/{list_name}/unused")
            assert cleaned.status_code == 200, cleaned.text
        assert "Cubism" not in names(lists(client), "styles")

    assert entry(lists(client), "styles", "Cubism")["count"] == 1
    assert entry(lists(client), "tags", "Regattas")["count"] == 1


def test_missing_art_follows_the_switch_for_reading_file_names(
    client: TestClient, art_root: Path
) -> None:
    """What the user cleared stays empty."""
    klee, monet = "Paul Klee - Garden (1901).png", "Claude Monet - Poppies (1873).png"
    hang_named(art_root, klee, monet)
    rescan(client)
    save(client, {"artist": "Somebody"}, f"Named/{monet}")
    save(client, {"artist": None}, f"Named/{monet}")
    with lent_out(client, art_root, "Named"):
        switch(client, True)

    assert named(client, klee) == ("Garden", "Paul Klee", 1901)
    assert named(client, monet) == ("Poppies", None, 1873)


def test_art_in_a_folder_that_returns_under_another_name_is_still_art(
    client: TestClient, art_root: Path
) -> None:
    mark_folders(client, {"Albums/Nested": "art"})
    with lent_out(client, art_root, "Albums/Nested", "Lent"):
        pass

    assert detail(client, "Lent/Blue-Ray.png")["kind"] == "art"


def test_a_folder_that_returns_under_another_name_is_art_without_its_deleted_works(
    client: TestClient, art_root: Path
) -> None:
    """One that was deleted long ago is missing for good, and the mark waits for it
    too."""
    make_image(art_root / "Albums" / "Nested" / "Deleted.png", (27, 9, 3))
    rescan(client)
    mark_folders(client, {"Albums/Nested": "art"})
    (art_root / "Albums" / "Nested" / "Deleted.png").rename(
        art_root.with_name("deleted.png")
    )
    rescan(client)
    with lent_out(client, art_root, "Albums/Nested", "Lent"):
        pass
    assert detail(client, "Lent/Blue-Ray.png")["kind"] == "art"

    (art_root / "Albums" / "Nested").mkdir()
    art_root.with_name("deleted.png").rename(
        art_root / "Albums" / "Nested" / "Deleted.png"
    )
    rescan(client)
    assert detail(client, "Albums/Nested/Deleted.png")["kind"] == "art"


def test_a_mark_waits_until_all_of_its_folder_is_back(
    client: TestClient, art_root: Path
) -> None:
    """One work that turns up elsewhere says nothing about the pictures there."""
    make_image(art_root / "Inbox" / "Holiday.png", (3, 9, 27))
    make_image(art_root / "Albums" / "Nested" / "Second.png", (27, 9, 3))
    rescan(client)
    mark_folders(client, {"Albums/Nested": "art"})
    with lent_out(client, art_root, "Albums/Nested") as away:
        (away / "Blue-Ray.png").rename(art_root / "Inbox" / "Blue-Ray.png")
        rescan(client)
        assert detail(client, "Inbox/Holiday.png")["kind"] == "other"

    assert detail(client, "Albums/Nested/Second.png")["kind"] == "art"


def test_a_mark_stays_for_the_works_that_went_missing_as_another_moved(
    client: TestClient, art_root: Path
) -> None:
    make_image(art_root / "Albums" / "Nested" / "Second.png", (27, 9, 3))
    rescan(client)
    mark_folders(client, {"Albums/Nested": "art"})
    (art_root / "Moved").mkdir()
    (art_root / BLUE_RAY).rename(art_root / "Moved" / "Blue-Ray.png")
    with lent_out(client, art_root, "Albums/Nested"):
        assert detail(client, "Moved/Blue-Ray.png")["kind"] == "art"

    assert detail(client, "Albums/Nested/Second.png")["kind"] == "art"


@pytest.mark.parametrize("back", [BLUE_RAY, "Elsewhere.png"])
def test_a_suggestion_reaches_the_missing_work_that_it_was_made_for(
    client: TestClient, art_root: Path, back: str
) -> None:
    mark_folders(client, {"": "art"})
    catalog: Catalog = client.app.state.catalog  # type: ignore[attr-defined]
    for suggested in (
        Suggested("tag", "Regattas", "Boats that race."),
        Suggested("style", "Tonalism", "Soft light in a few tones."),
    ):
        curation = Curation("curated", "Notes.", suggestions=(suggested,))
        catalog.save_curation(detail(client, BLUE_RAY)["id"], curation)

    def add_suggested(list_name: str, name: str) -> None:
        address = f"/api/lists/suggestions/{list_name}"
        assert client.post(address, json={"name": name}).status_code == 200

    with lent_out(client, art_root, BLUE_RAY, back):
        add_suggested("tags", "Regattas")
    add_suggested("styles", "Tonalism")

    work = detail(client, back)
    assert (work["tags"], work["style"]) == (["Regattas"], "Tonalism")
