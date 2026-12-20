"""Browser test helpers for artworks with artists, years, tags, and collections."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import Page

from support.files import make_image

COAST = {"tags": ["Sea"], "collections": ["Monet by the sea"]}
WORKS: dict[str, dict[str, Any]] = {
    "Cliffs": {"title": "Étretat", "artist": "Claude Monet", "year": 1885, **COAST},
    "Poppies": {"title": "Monkshood", "artist": "claude  monet", "year": 1873},
    "Harbor": {"title": "Harbor", "artist": "Paul Signac", "year": 1891, **COAST},
    "Squares": {"title": "Squares", "artist": "Piet Mondrian", "tags": ["monochrome"]},
    "Old": {"title": "Saint Simon", "year": 1580},
}


def hang_works(art_root: Path, works: dict[str, dict[str, Any]] = WORKS) -> None:
    """Make an artwork for each sidecar, in a folder that has Monet in its name."""
    for index, (name, fields) in enumerate(works.items()):
        make_image(art_root / "Monet and others" / f"{name}.png", (index, 90, 70))
        sidecar = art_root / "Monet and others" / f"{name}.json"
        sidecar.write_text(json.dumps(fields), encoding="utf-8")


def filters_in_address(page: Page) -> dict[str, list[str]]:
    """Return what the address says about the filters."""
    return parse_qs(urlsplit(page.url).query)
