"""Browser test helpers for moving along a wall and between its artworks."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import Browser, Frame, Page, Route

from pages.wall import wait_for_artwork
from support.addresses import plain
from support.files import artwork_id_of, make_image
from support.server import running_server


def piece_id(tmp_path: Path, number: int) -> str:
    """Return the Artwork ID of a numbered artwork."""
    return artwork_id_of(tmp_path / "art" / f"Piece_{number:03d}.png")


@contextmanager
def numbered_wall(
    browser: Browser, tmp_path: Path, count: int, **options: object
) -> Iterator[Page]:
    """Open a wall of numbered artworks, "Piece 000" and on."""
    for index in range(count):
        color = (index % 256, 40, 60 + index // 256)
        make_image(tmp_path / "art" / f"Piece_{index:03d}.png", color)
    options.setdefault("viewport", {"width": 1000, "height": 700})
    with running_server(tmp_path / "art", tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url, **options)
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        yield page


def wait_for_detail(page: Page, title: str) -> None:
    """Wait until an artwork is the one on the detail page."""
    page.get_by_role("heading", level=1, name=title, exact=True).wait_for()


def wait_for_zoom(page: Page | Frame) -> None:
    """Wait until a zoom between the wall and an artwork is over. Until then the
    browser shows pictures of the pages, which nothing can be clicked on."""
    page.wait_for_function("document.documentElement.dataset.zoom === undefined")


def fake_catalog(page: Page, sections: list[tuple[str, int]]) -> None:
    """Answer from a catalog too large to make on disk, by folder and count."""
    template = page.request.get("/api/art").json()["items"][0]
    total = sum(count for _, count in sections)

    def batch(route: Route) -> None:
        query = parse_qs(urlsplit(plain(route.request.url)).query)
        start = int(query.get("offset", ["0"])[0])
        if "after" in query:
            start = int(query["after"][0]) + 1
        items = [
            {**template, "id": str(index), "title": f"Work {index}"}
            for index in range(start, min(total, start + 48))
        ]
        page_of_wall = {"items": items, "total": total, "works": total, "snapshot": 1}
        route.fulfill(json=page_of_wall)

    payload = {
        "snapshot": 1,
        "group": "folder",
        "sections": [
            {
                "key": folder,
                "name": folder,
                "language": None,
                "other_name": None,
                "count": count,
            }
            for folder, count in sections
        ],
        "renamed": {},
        "called": {},
    }
    page.route("**/api/art?*", batch)
    page.route("**/api/art/sections?*", lambda route: route.fulfill(json=payload))
