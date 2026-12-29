"""That a work keeps its texts in every language, whatever happens to its files."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import CURATOR, USER
from artwall.artworks.texts import Text, Texts
from artwall.artworks.work_texts import WORK_PARTS
from support.client import rescan
from support.copies import copy_to, missing
from support.edit_requests import SUNSET, detail
from support.files import make_image
from support.language_requests import speak
from support.work_texts import give_texts, stored_texts

COPY = "Zoo/Evening.jpg"


@pytest.fixture
def texts(client: TestClient) -> list[Texts]:
    """The texts of a work with every kind of them."""
    give_texts(client, "title", en=Text("Evening", USER), nl=Text("Avond", USER))
    give_texts(
        client,
        "description",
        en=Text("Ships.", CURATOR),
        nl=Text("Schepen.", CURATOR, made_from="en", outdated=True),
        und=Text("Boote.", USER),
    )
    give_texts(client, "notes", en=Text("Found.", CURATOR), nl=Text("", USER))
    return all_texts(client, SUNSET)


def all_texts(client: TestClient, path: str) -> list[Texts]:
    return [stored_texts(client, part, path) for part in WORK_PARTS]


@pytest.mark.parametrize("chosen", ["en", "nl"])
def test_after_a_scan_and_a_changed_file(
    client: TestClient, art_root: Path, texts: list[Texts], chosen: str
) -> None:
    speak(client, chosen)
    rescan(client)
    assert all_texts(client, SUNSET) == texts

    make_image(art_root / SUNSET, (1, 2, 3))
    rescan(client)
    assert all_texts(client, SUNSET) == texts


def test_a_changed_copy_takes_them_along(
    client: TestClient, art_root: Path, texts: list[Texts]
) -> None:
    copy_to(art_root, SUNSET, COPY)
    rescan(client)
    make_image(art_root / COPY, (1, 2, 3))
    rescan(client)

    assert detail(client, COPY)["id"] != detail(client)["id"]
    assert all_texts(client, COPY) == texts
    assert all_texts(client, SUNSET) == texts


def test_while_a_work_is_missing_and_once_it_returns(
    client: TestClient, art_root: Path, texts: list[Texts]
) -> None:
    content = (art_root / SUNSET).read_bytes()
    (art_root / SUNSET).unlink()
    rescan(client)
    assert missing(client) == (1, 0)
    assert all_texts(client, SUNSET) == texts

    (art_root / SUNSET).write_bytes(content)
    rescan(client)
    assert missing(client) == (0, 0)
    assert all_texts(client, SUNSET) == texts
