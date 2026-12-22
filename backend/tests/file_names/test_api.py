"""Switching the reading of file names on and off, through the API."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from support.client import ClientFactory, rescan
from support.edit_requests import USER, detail, save
from support.file_name_requests import (
    file_names,
    hang_named,
    hang_paintings,
    named,
    switch,
)

KISS = "Gustav Klimt - The Kiss (1908).jpg"


def test_it_is_on_after_a_scan_that_found_many(
    art_root: Path, client_factory: ClientFactory
) -> None:
    hang_paintings(art_root)

    with client_factory() as client:
        assert file_names(client) == {
            "read": True,
            "pictures": 23,
            "named": 20,
            "example": "Paul Klee - Garden 000 (1901).png",
        }


def test_it_is_off_while_few_pictures_are_named_so(client: TestClient) -> None:
    assert file_names(client) == {
        "read": False,
        "pictures": 3,
        "named": 0,
        "example": None,
    }


def test_switching_it_on_fills_in_art_that_is_there_and_art_that_is_new(
    art_root: Path, client_factory: ClientFactory
) -> None:
    hang_named(art_root, KISS)

    with client_factory() as client:
        assert named(client, KISS) == ("Gustav Klimt The Kiss (1908)", None, None)
        before = client.get("/api/scan/status").json()["snapshot"]

        assert switch(client, on=True)["read"] is True

        assert named(client, KISS) == ("The Kiss", "Gustav Klimt", 1908)
        # So that open walls follow.
        assert client.get("/api/scan/status").json()["snapshot"] > before
        found = client.get("/api/art", params={"artist": "Gustav Klimt"}).json()
        assert found["total"] == 1
        hang_named(art_root, "Franz Marc - The Yellow Cow.jpg")
        rescan(client)
        assert named(client, "Franz Marc - The Yellow Cow.jpg") == (
            "The Yellow Cow",
            "Franz Marc",
            None,
        )


def test_switching_it_off_keeps_what_was_read_and_reads_no_more(
    art_root: Path, client_factory: ClientFactory
) -> None:
    hang_paintings(art_root)
    garden = "Paul Klee - Garden 000 (1901).png"

    with client_factory() as client:
        assert switch(client, on=False)["read"] is False
        hang_named(art_root, KISS)
        rescan(client)

        assert named(client, garden) == ("Garden 000", "Paul Klee", 1901)
        assert named(client, KISS) == ("Gustav Klimt The Kiss (1908)", None, None)


def test_a_user_who_switched_it_off_is_not_overruled_after_a_restart(
    art_root: Path, client_factory: ClientFactory
) -> None:
    hang_paintings(art_root)
    with client_factory() as client:
        switch(client, on=False)

    with client_factory() as client:
        rescan(client)
        assert file_names(client)["read"] is False


def test_what_a_user_filled_in_or_cleared_stays(
    art_root: Path, client_factory: ClientFactory
) -> None:
    other = "Franz Marc - The Tiger (1912).jpg"
    hang_named(art_root, KISS, other)

    with client_factory() as client:
        save(client, {"title": "Lovers", "year": 1907}, f"Named/{KISS}")
        save(client, {"artist": "Marc", "year": 1912}, f"Named/{other}")
        save(client, {"artist": None, "year": None}, f"Named/{other}")

        switch(client, on=True)

        assert named(client, KISS) == ("Lovers", "Gustav Klimt", 1907)
        assert named(client, other) == ("The Tiger", None, None)
        assert detail(client, f"Named/{KISS}")["origins"]["title"] == USER


def test_what_the_files_themselves_tell_stays(
    art_root: Path, client_factory: ClientFactory
) -> None:
    hang_named(art_root, KISS)
    sidecar = (art_root / "Named" / KISS).with_suffix(".json")
    sidecar.write_text('{"title": "Lovers", "year": 1907}', encoding="utf-8")

    with client_factory() as client:
        switch(client, on=True)

        assert named(client, KISS) == ("Lovers", "Gustav Klimt", 1907)


def test_the_title_of_a_renamed_file_is_read_too(
    art_root: Path, client_factory: ClientFactory
) -> None:
    """It kept the title that Artwall made of its name before."""
    hang_named(art_root, "IMG_1234.jpg")

    with client_factory() as client:
        folder = art_root / "Named"
        (folder / "IMG_1234.jpg").rename(folder / "Klimt.jpg")
        rescan(client)
        (folder / "Klimt.jpg").rename(folder / KISS)
        rescan(client)
        assert named(client, KISS)[0] == "IMG 1234"

        switch(client, on=True)

        assert named(client, KISS) == ("The Kiss", "Gustav Klimt", 1908)


def test_only_on_or_off_is_accepted(client: TestClient) -> None:
    for wrong in ({}, {"read": "yes"}, {"read": None}, {"read": True, "more": 1}):
        assert client.put("/api/file-names", json=wrong).status_code == 422
    assert file_names(client)["read"] is False
