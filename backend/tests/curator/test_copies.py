"""What the Curator gets of art that is in several folders: only the names of files in
folders that count as art."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from artwall.curator.curator import Curator
from artwall.curator.task import Ways
from support.client import rescan
from support.copies import copy_to
from support.curator_runs import artwork_id, mark_folders
from support.edit_requests import detail
from support.files import make_image
from support.tool_answers import answers

WELLE = "Seascapes/Die Welle.jpg"


def everything_about(curator: Curator, work: str) -> list[Any]:
    """Return what every tool that reads the art tells, of all of it and of one."""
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


def test_it_gets_the_names_of_all_files_in_art_folders(
    client: TestClient, curator: Curator, art_root: Path
) -> None:
    """In the order of the wall, and each folder counts the works that are in it."""
    copy_to(art_root, WELLE, "By Artist/Hokusai/Wave.jpg", "By Artist/Signac/IMG_1.jpg")
    rescan(client)

    folders, found, read, picture = everything_about(
        curator, artwork_id(client, "Wave.jpg")
    )

    assert folders["folders"] == [
        {"folder": "By Artist/Hokusai", "works": 1},
        {"folder": "By Artist/Signac", "works": 3},
        {"folder": "Seascapes", "works": 1},
    ]
    assert found["total"] == 3
    [work] = [one for one in found["works"] if one["file"] == "Wave.jpg"]
    for told in (work, read):
        assert (told["file"], told["folder"]) == ("Wave.jpg", "By Artist/Hokusai")
        assert told["copies"] == [
            {"file": "IMG_1.jpg", "folder": "By Artist/Signac"},
            {"file": "Die Welle.jpg", "folder": "Seascapes"},
        ]
    assert "copies" not in found["works"][-1]
    assert picture["picture"] == "Wave.jpg"


def test_it_never_gets_the_names_of_other_folders(
    client: TestClient, curator: Curator, art_root: Path
) -> None:
    """Not of one without a mark either, where the work hangs and got its title."""
    hidden = "A secret/Hidden name.jpg"
    make_image(art_root / hidden, (200, 220, 10))
    others = ("Gone/Vanished.jpg", "By Artist/Signac/Lost.jpg")
    copy_to(art_root, hidden, "Seascapes/New name.jpg", *others)
    rescan(client)
    (art_root / "Gone" / "Vanished.jpg").unlink()
    (art_root / "By Artist" / "Signac" / "Lost.jpg").unlink()
    rescan(client)
    work = detail(client, hidden)
    assert (work["title"], work["kind"]) == ("Hidden name", "art")

    told = everything_about(curator, work["id"])

    text = json.dumps(told)
    for name in ("secret", "Hidden", "Gone", "Vanished", "Lost"):
        assert name not in text
    read = told[2]
    assert (read["file"], read["folder"]) == ("New name.jpg", "Seascapes")
    assert read["title"] == "New name"


def test_of_art_by_the_users_choice_alone_it_gets_where_it_hangs(
    client: TestClient, curator: Curator, art_root: Path
) -> None:
    copy_to(art_root, "AI images/Prompt - neon cat.png", "Family photos/Us.png")
    rescan(client)
    cat = artwork_id(client, "Prompt - neon cat.png")
    client.patch(f"/api/art/{cat}", json={"kind": "art"})

    folders, _, read, _ = told = everything_about(curator, cat)

    assert {"folder": "AI images", "works": 1} in folders["folders"]
    assert (read["file"], read["folder"]) == ("Prompt - neon cat.png", "AI images")
    assert "Us.png" not in json.dumps(told)
    assert "Family" not in json.dumps(told)

    # Until one of its folders counts as art.
    mark_folders(client, {"Family photos": "art"})
    read = everything_about(curator, cat)[2]
    assert (read["file"], read["folder"]) == ("Us.png", "Family photos")
    assert "neon" not in json.dumps(read)
