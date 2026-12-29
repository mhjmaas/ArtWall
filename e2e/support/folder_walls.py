"""Browser test helpers for a wall with several folders."""

from __future__ import annotations

import zlib
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Browser, Locator, Page

from pages.wall import wait_for_artwork
from support.files import make_image
from support.server import running_server

DESKTOP = {"width": 1440, "height": 900}
TABLET = {"width": 820, "height": 1180}
PHONE = {"width": 390, "height": 844}
SMALL_PHONE = {"width": 360, "height": 640}
LANDSCAPE_PHONE = {"width": 844, "height": 390}

# Headings whose words leave their box, or that touch an artwork.
HEADING_PROBLEMS = """() => {
    const overlap = (a, b) => a.left < b.right && b.left < a.right &&
        a.top < b.bottom && b.top < a.bottom;
    const places = [...document.querySelectorAll('#wall a')]
        .map((place) => place.getBoundingClientRect());
    const wall = document.querySelector('#wall').getBoundingClientRect();
    return [...document.querySelectorAll('.hung-heading')].flatMap((heading) => {
        const words = document.createRange();
        words.selectNodeContents(heading);
        const inked = words.getBoundingClientRect();
        const box = heading.getBoundingClientRect();
        const fits = inked.right <= box.right + 1 && inked.top >= wall.top &&
            inked.bottom <= wall.bottom && !places.some((place) => overlap(place, box));
        return fits ? [] : [heading.textContent];
    });
}"""


def fill_folders(art_root: Path, folders: dict[str, int]) -> None:
    """Make folders of artworks that all differ, named after their folder."""
    for folder, count in folders.items():
        # Also different from those of folders that come later.
        shade = zlib.crc32(folder.encode())
        for index in range(count):
            name = f"{folder.rpartition('/')[2]} {index:03d}.png"
            color = (index, shade % 256, shade // 256 % 256)
            make_image(art_root / folder / name, color)


@contextmanager
def open_folders(
    browser: Browser,
    tmp_path: Path,
    folders: dict[str, int],
    screen: dict[str, int] = DESKTOP,
    path: str = "/",
) -> Iterator[Page]:
    """Open the wall of a library with these folders."""
    fill_folders(tmp_path / "art", folders)
    with running_server(tmp_path / "art", tmp_path / "data") as base_url:
        page = browser.new_page(
            base_url=base_url, viewport=screen, reduced_motion="reduce"
        )
        # The first scan may still be running, and its snapshots would add requests.
        page.request.post("/api/rescan")
        page.goto(path, wait_until="domcontentloaded")
        wait_for_artwork(page)
        yield page


def wait_for_a_heading(page: Page) -> None:
    """Wait until the wall has a heading."""
    page.locator(".hung-heading").first.wait_for()


def heading_words(page: Page) -> list[list[str]]:
    """Return the lines of every heading on the wall, in document order. Copies of the
    last ones can still lie over it while the art is rearranged."""
    return [
        text.split("\n")
        for text in page.locator("#wall .hung-heading").evaluate_all(
            "(all) => all.map((one) => [...one.children]"
            ".map((line) => line.textContent).join('\\n'))"
        )
    ]


def heading_line(page: Page, words: str) -> Locator:
    """Return a small line of a heading on the wall."""
    return page.locator("#wall .hung-heading p", has_text=words)


def wait_for_headings(page: Page, expected: list[list[str]]) -> None:
    """Wait until the headings have exactly these lines, in document order."""
    page.wait_for_function(
        """(expected) => {
            const headings = [...document.querySelectorAll('.hung-heading')]
                .map((one) => [...one.children]
                    .map((line) => line.textContent).join('\\n').split('\\n'));
            return JSON.stringify(headings) === JSON.stringify(expected);
        }""",
        arg=expected,
    )


def slider(page: Page) -> Locator:
    """Return the wall map's control."""
    return page.get_by_role("slider", name="Position along the wall")
