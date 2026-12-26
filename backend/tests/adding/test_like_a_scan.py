"""Bringing a missing work back leaves the catalog as copying its file there and
scanning does."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.config import Settings
from support.catalog_state import everything
from support.client import rescan, wait_for_initial_scan
from support.copies import copy_to
from support.edit_requests import detail
from support.edit_requests import save as edit
from support.files import make_image
from support.pictures_to_add import (
    delete_unnoticed,
    lose,
    mark,
    marks,
    put,
    sent,
)

LION = "Zoo/Lion.png"
DETAILS = {
    "title": "Mine",
    "style": "Cubism",
    "tags": ["Regattas"],
    "collections": ["Top 10"],
}


@contextmanager
def _wall(settings: Settings, where: Path) -> Iterator[tuple[TestClient, Path]]:
    """Hang the same pictures in an art root of its own."""
    art_root = where / "art"
    make_image(art_root / LION, (1, 2, 3))
    make_image(art_root / "Prints/Etching.png", (60, 60, 60))
    make_image(art_root / "Albums/Sea.png", (9, 60, 60))
    own = replace(settings, art_root=art_root, data_dir=where / "data")
    with TestClient(create_app(own)) as client:
        wait_for_initial_scan(client)
        yield client, art_root


def _state(client: TestClient) -> dict[str, Any]:
    state = everything(client)
    state["marks"] = marks(client)
    del state["folders"]["root"]
    for work in state["works"]:
        del work["modified_at"]
    return state


@pytest.mark.parametrize("noticed", [True, False], ids=["missing", "just deleted"])
@pytest.mark.parametrize("folder", ["Prints", "Zoo", "New"])
@pytest.mark.parametrize("copies", [(), ("Albums/Copy.png",), ("A/1.png", "Z/2.png")])
@pytest.mark.parametrize(
    "marked",
    [
        {"": "art"},
        {"Zoo": "ai-image", "Prints": "art", "": "other"},
        {"Zoo": "art", "Prints": "other", "Albums": "ai-image", "": "art"},
        {"Zoo": "other", "Prints": "ai-image", "": "art"},
    ],
)
def test_it_is_as_after_a_scan(
    settings: Settings,
    tmp_path: Path,
    marked: dict[str, str],
    copies: tuple[str, ...],
    folder: str,
    noticed: bool,
) -> None:
    found = []
    for way in ("added", "scanned"):
        with _wall(settings, tmp_path / way) as (client, art_root):
            copy_to(art_root, LION, *copies)
            rescan(client)
            for one, kind in marked.items():
                mark(client, one, kind)
            edit(client, DETAILS, detail_path(client, art_root))
            for path in (LION, *copies):
                if noticed:
                    content = lose(client, art_root, path)
                else:
                    content = delete_unnoticed(client, art_root, path)
            (art_root / folder).mkdir(exist_ok=True)
            # Another name, or the whole folder may seem to have moved.
            name = "Cat.png"
            if way == "added":
                answer = put(client, sent(client, content, name)["id"], folder)
                assert answer.status_code == 200, answer.text
                assert answer.json()["returned"] is True
                added = _state(client)
                rescan(client)
                assert _state(client) == added
            else:
                (art_root / folder / name).write_bytes(content)
                rescan(client)
            found.append(_state(client))
    assert found[0] == found[1]


def detail_path(client: TestClient, art_root: Path) -> str:
    """Return where the lion hangs, of all its places."""
    content = (art_root / LION).read_bytes()
    known = sent(client, content)["known"]
    path: str = known["artwork"]["relative_path"]
    assert detail(client, path)["id"] == known["artwork"]["id"]
    return path
