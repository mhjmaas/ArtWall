"""Starting an Artwall for the screens of a place, with art that every kind of screen
has something to say about."""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from functools import partial
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

from artwall.core.addresses import to_address
from pages.curator_notes import MATCH
from support.fake_model import open_model
from support.fake_source import BEDROOM, open_museum
from support.fake_tavily import open_tavily
from support.fake_wikiart import open_wikiart
from support.files import make_image
from support.museum_pictures import PICTURE_PATH, picture
from support.server import running_server
from walk.place import Stage

COAST = {"tags": ["sea", "regattas"], "collections": ["Monet by the sea"]}
WORKS: dict[str, dict[str, Any]] = {
    "Coast/Cliffs": {
        "title": "Étretat",
        "artist": "Claude Monet",
        "year": 1885,
        "description": "The cliffs of Normandy.",
        **COAST,
    },
    "Coast/Poppies": {"title": "Poppies", "artist": "Claude Monet", "year": 1873},
    "Coast/Harbor": {
        "title": "Saint-Tropez",
        "artist": "Paul Signac",
        "year": 1901,
        **COAST,
    },
    "Squares/Squares": {"title": "Victory", "artist": "Piet Mondrian", "year": 1944},
    "Squares/Old": {"title": "Saint Simon", "year": 1580, "tags": ["portrait", "gold"]},
    "Unsorted/Sunset": {},
}
"""The works that hang, by their file, with what their sidecars say. The tag portrait is
one of the starter lists, which have it in every language."""

STYLES = {"Étretat": "Impressionism", "Saint-Tropez": "Neo-Impressionism"}
"""The styles that the user chose, because sidecars have none."""


def hang(art_root: Path, works: Mapping[str, dict[str, Any]] = WORKS) -> None:
    """Make a picture and a sidecar for each work."""
    for number, (name, details) in enumerate(works.items()):
        picture_file = art_root / f"{name}.png"
        make_image(picture_file, (40 * number, 90, 170 - 20 * number))
        if details:
            picture_file.with_suffix(".json").write_text(
                json.dumps(details), encoding="utf-8"
            )


KINDS = {"Coast": "art", "Unsorted": "art", "Squares": "other"}
"""What the user marked each folder as."""


def _change(url: str, method: str, path: str, **values: object) -> None:
    body = json.dumps(values).encode()
    headers = {"Content-Type": "application/json"}
    urlopen(Request(f"{url}{path}", body, headers, method=method)).close()


def _works(url: str) -> list[dict[str, Any]]:
    with urlopen(f"{url}/api/art") as answer:
        found: list[dict[str, Any]] = json.load(answer)["items"]
    return found


def _describe(url: str) -> None:
    """Mark the folders, and give the works that hang their styles."""
    change = partial(_change, url)
    change("POST", "/api/rescan")
    for folder, kind in KINDS.items():
        change("PUT", "/api/folders/mark", folder=folder, kind=kind)
    for work in _works(url):
        if style := STYLES.get(work["title"]):
            change("PATCH", f"/api/art/{to_address(work['id'])}", style=style)


@contextmanager
def stage(
    tmp_path: Path, works: Mapping[str, dict[str, Any]] = WORKS, **server: Any
) -> Iterator[Stage]:
    """Run an Artwall with these works. Beside it are a museum, a model, WikiArt, and
    Tavily, which it does not know yet or has no keys for."""
    (tmp_path / "art").mkdir(exist_ok=True)
    hang(tmp_path / "art", works)
    with (
        open_museum() as museum,
        open_model(script=MATCH) as model,
        open_wikiart() as wikiart,
        open_tavily() as tavily,
        running_server(
            tmp_path / "art",
            tmp_path / "data",
            wikiart=wikiart.base,
            tavily=tavily.base,
            **server,
        ) as url,
    ):
        if works:
            _describe(url)
        museum.answers["/search"] = {"data": [BEDROOM]}
        museum.answers[PICTURE_PATH] = picture()
        try:
            yield Stage(url, tmp_path / "art", museum, model, wikiart, tavily)
        finally:
            model.gate.set()


@contextmanager
def with_same_names(tmp_path: Path) -> Iterator[Stage]:
    """The same with a tag and a collection that a user made in each language. The tags
    are called as the starter tag harbour is in the other one, so that two have one name
    whichever language Artwall is in."""
    with stage(tmp_path) as made:
        change = partial(_change, made.url)
        for language, tag, collection in (
            ("en", "haven", "Quiet Evenings"),
            ("nl", "harbour", "Voor de logeerkamer"),
        ):
            change("PUT", "/api/language", language=language)
            change("POST", "/api/lists/tags", name=tag)
            change("POST", "/api/lists/collections", name=collection)
        change("PUT", "/api/language", language="en")
        for work, tags in zip(
            _works(made.url),
            (["harbour"], ["haven"], ["harbour", "sea"], ["haven"], ["sea"]),
            strict=False,
        ):
            address = f"/api/art/{to_address(work['id'])}"
            change("PATCH", address, tags=tags, collections=["Quiet Evenings"])
        yield made
