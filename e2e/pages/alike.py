"""Browser test helpers for a picture to add that may be there already, in another
file."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, FilePayload, Locator, Page

from pages.adding import file, mark, wall_to_add_to
from support.paintings import as_jpeg, painting
from support.serving import PRINTS_AT_ONCE
from support.waiting import wait_until

ALIKE = "**/api/pictures-to-add/*/alike*"
MAY_HAVE = "You may have this already"
CHECKING = "Checking whether you have this already…"
HARBOR = "Museum/Harbor.jpg"
TALL = "Museum/Tall.jpg"


def _prints(data: Path) -> int:
    try:
        with closing(sqlite3.connect(data / "prints.sqlite3")) as connection:
            count: int = connection.execute("SELECT count(*) FROM prints").fetchone()[0]
            return count
    except sqlite3.Error:  # It is just being made.
        return 0


def wait_for_prints(page: Page, tmp_path: Path) -> None:
    """Wait until every work that hangs can be recognized."""
    works = page.request.get("/api/art").json()["total"]
    wait_until(page, lambda: _prints(tmp_path / "data") == works, "the prints")


@contextmanager
def wall_with_paintings(
    browser: Browser, art_root: Path, tmp_path: Path, copies: int = 0, **options: Any
) -> Iterator[Page]:
    """Open a wall with paintings that Artwall can recognize, and more files of one of
    them, called Copy 1 and so on."""
    (art_root / "Museum").mkdir()
    (art_root / HARBOR).write_bytes(as_jpeg(painting(1)))
    (art_root / TALL).write_bytes(as_jpeg(painting(2, (720, 1080))))
    for number in range(1, copies + 1):
        content = as_jpeg(painting(1), quality=80 - 20 * number)
        (art_root / f"Museum/Copy {number}.jpg").write_bytes(content)
    with wall_to_add_to(
        browser, art_root, tmp_path, environment={PRINTS_AT_ONCE: "1"}, **options
    ) as page:
        wait_for_prints(page, tmp_path)
        mark(page, "", "art")
        yield page


def other_file(number: int = 1) -> FilePayload:
    """Return a smaller file of a painting, to choose."""
    small = painting(number).resize((640, 480))
    return file(as_jpeg(small, quality=70), "IMG_1.jpg")


def work_there(page: Page, title: str) -> Locator:
    """Return one of the works that hang already, with what can be done with it."""
    return page.get_by_role("group", name=title, exact=True)


def use(page: Page, title: str) -> Locator:
    """Return the button that takes over the details of a work."""
    return work_there(page, title).get_by_role("button", name="Use its details")


def undo(page: Page, title: str) -> Locator:
    """Return the button that takes them out again."""
    return work_there(page, title).get_by_role("button", name="Undo")
