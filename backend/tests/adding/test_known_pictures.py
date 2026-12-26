"""What the answer to sending a picture says about a work that is the very same file."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.client import rescan
from support.copies import copy_to
from support.edit_requests import BLUE_RAY, SUNSET, detail
from support.edit_requests import save as edit
from support.files import file_snapshot
from support.pictures_to_add import (
    ADDRESS,
    delete_unnoticed,
    lose,
    mark,
    picture,
    sent,
)


def test_a_new_picture_is_not_known(client: TestClient) -> None:
    assert sent(client, picture())["known"] is None


def test_a_file_that_hangs_leads_to_its_work_under_any_name(
    client: TestClient, art_root: Path
) -> None:
    before = file_snapshot(art_root)
    told = sent(client, (art_root / SUNSET).read_bytes(), "Other.png")
    assert told["known"] == {"artwork": detail(client), "was_in": None}
    assert file_snapshot(art_root) == before
    # A page that lost what it knew hears it again.
    assert client.get(f"{ADDRESS}/{told['id']}").json() == told


def test_the_file_of_a_missing_work_tells_what_is_stored(
    client: TestClient, art_root: Path
) -> None:
    mark(client, "Albums/Nested", "ai-image")
    work = edit(client, {"title": "Mine", "tags": ["Boats"]}, BLUE_RAY)
    content = lose(client, art_root, BLUE_RAY)
    known = sent(client, content, "Other.png")["known"]
    for name in ("id", "title", "tags", "origins", "kind", "curation_status"):
        assert known["artwork"][name] == work[name], name
    assert known["was_in"] == {
        "folder": "Albums/Nested",
        "is_there": True,
        "marks": [
            {
                "folder": "Albums/Nested",
                "kind": "ai-image",
                "marked": "Albums/Nested",
            }
        ],
    }


def test_it_tells_which_folder_has_the_mark(client: TestClient, art_root: Path) -> None:
    mark(client, "Albums", "other")
    content = lose(client, art_root, BLUE_RAY)
    assert sent(client, content)["known"]["was_in"]["marks"] == [
        {"folder": "Albums/Nested", "kind": "other", "marked": "Albums"}
    ]


def test_it_tells_when_the_folder_is_gone(client: TestClient, art_root: Path) -> None:
    content = lose(client, art_root, BLUE_RAY)
    (art_root / BLUE_RAY).parent.rmdir()
    was_in = sent(client, content)["known"]["was_in"]
    assert was_in == {"folder": "Albums/Nested", "is_there": False, "marks": []}


def test_of_several_places_it_tells_one_that_is_there(
    client: TestClient, art_root: Path
) -> None:
    copy_to(art_root, BLUE_RAY, "Zoo/Blue.png")
    rescan(client)
    content = lose(client, art_root, "Zoo/Blue.png", BLUE_RAY)
    (art_root / BLUE_RAY).parent.rmdir()
    was_in = sent(client, content)["known"]["was_in"]
    assert (was_in["folder"], was_in["is_there"]) == ("Zoo", True)


def test_a_work_of_which_no_file_opens_counts_as_missing(
    client: TestClient, art_root: Path
) -> None:
    copy_to(art_root, SUNSET, "Zoo/Evening.jpg")
    rescan(client)
    content = delete_unnoticed(client, art_root, SUNSET)
    assert sent(client, content)["known"]["was_in"] is None
    delete_unnoticed(client, art_root, "Zoo/Evening.jpg")
    assert sent(client, content)["known"]["was_in"]["folder"] == "Albums"


def test_what_is_known_is_looked_up_again(client: TestClient, art_root: Path) -> None:
    content = (art_root / SUNSET).read_bytes()
    id = sent(client, content)["id"]

    def known() -> Any:
        return client.get(f"{ADDRESS}/{id}").json()["known"]

    assert known()["was_in"] is None
    lose(client, art_root, SUNSET)
    assert known()["was_in"]["folder"] == "Albums"
    told = {"works": 1, "copies": 0}
    assert client.delete("/api/scan/missing", params=told).is_success
    assert known() is None


@pytest.mark.parametrize("returns", [False, True])
def test_an_earlier_id_is_not_the_same_file(
    client: TestClient, art_root: Path, returns: bool
) -> None:
    """The work went on with other content, and so did its details."""
    earlier = (art_root / SUNSET).read_bytes()
    (art_root / SUNSET).write_bytes(picture())
    rescan(client)
    if returns:
        lose(client, art_root, SUNSET)
    assert sent(client, earlier)["known"] is None
