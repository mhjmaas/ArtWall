"""Browser test helpers for dropping things on Artwall, as the browser tells of it."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from playwright.sync_api import FilePayload, Locator, Page

WORDS = "Drop it to add it to your wall"
JUST_ONE = "Artwall adds one picture at a time. Drop just one."


def words(page: Page) -> Locator:
    """Return the words over the wall while a file is over it."""
    return page.get_by_role("heading", name=WORDS)


def all_words(page: Page) -> Locator:
    """Return all words over the wall while a file is over it, in any language."""
    return page.locator(".drop-words")


class Drag:
    """Files, folders, or something else that the pointer drags over the page.

    The browser itself tells the page of it, and does what it does by itself when the
    page takes nothing: it shows the file, in another tab.
    """

    def __init__(self, page: Page, *paths: Path, text: str = "") -> None:
        self._page = page
        self._session = page.context.new_cdp_session(page)
        self._data = {
            "items": [{"mimeType": "text/plain", "data": text}] if text else [],
            "files": [str(path) for path in paths],
            "dragOperationsMask": 1,
        }
        self._over = False

    def _tell(self, type: str, x: float, y: float) -> None:
        self._session.send(
            "Input.dispatchDragEvent",
            {"type": type, "x": x, "y": y, "data": self._data},  # type: ignore[dict-item]
        )

    def move(self, x: float, y: float) -> None:
        """Drag it to a place on the page."""
        if not self._over:
            self._tell("dragEnter", x, y)
            self._over = True
        self._tell("dragOver", x, y)

    def leave(self) -> None:
        """Drag it out of the window, which Chromium only tells a page of when there is
        a real pointer."""
        self._page.evaluate(
            """() => document.querySelector('main').dispatchEvent(
                new DragEvent('dragleave', { bubbles: true, relatedTarget: null }))"""
        )
        self._over = False

    def drop(self, x: float, y: float) -> None:
        """Let go of it."""
        self.move(x, y)
        self._tell("drop", x, y)
        self._over = False


def middle(place: Locator) -> tuple[float, float]:
    """Return the middle of something on the page."""
    box = place.bounding_box()
    assert box
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def on_disk(folder: Path, *files: FilePayload) -> list[Path]:
    """Save files somewhere that is not the art root, to drag them from there."""
    folder.mkdir(exist_ok=True)
    paths = [folder / one["name"] for one in files]
    for path, one in zip(paths, files, strict=True):
        path.write_bytes(one["buffer"])
    return paths


def drop(page: Page, paths: Sequence[Path], at: tuple[float, float]) -> None:
    """Drop files on a place on the page."""
    Drag(page, *paths).drop(*at)
