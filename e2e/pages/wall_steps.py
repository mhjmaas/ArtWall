"""Browser test helpers for stepping closer to the wall and back from it."""

from __future__ import annotations

from playwright.sync_api import Locator, Page

from support.folder_walls import DESKTOP

CALM = {"viewport": DESKTOP, "reduced_motion": "reduce"}
SCROLL_LEFT = "document.querySelector('.wall-scroller').scrollLeft"
# The most artworks that hang straight below each other.
ROWS = """() => {
    const columns = new Map();
    for (const place of document.querySelectorAll('#wall a')) {
        const left = place.getBoundingClientRect().left.toFixed(1);
        columns.set(left, (columns.get(left) ?? 0) + 1);
    }
    return Math.max(...columns.values());
}"""
# The title of the artwork on screen whose middle is nearest to the middle of the wall.
NEAREST_CENTER = """() => {
    const wall = document.querySelector('#wall').getBoundingClientRect();
    const distance = (place) => {
        const box = place.getBoundingClientRect();
        return Math.hypot(box.left + box.width / 2 - wall.width / 2,
            box.top + box.height / 2 - wall.height / 2);
    };
    const visible = (place) => {
        const box = place.getBoundingClientRect();
        return box.right > 0 && box.left < wall.width;
    };
    return [...document.querySelectorAll('#wall a')].filter(visible)
        .sort((a, b) => distance(a) - distance(b))[0].ariaLabel.split(',')[0];
}"""


def closer(page: Page) -> Locator:
    """Return the button for fewer, larger artworks."""
    return page.get_by_role("button", name="Step closer")


def back(page: Page) -> Locator:
    """Return the button for more, smaller artworks."""
    return page.get_by_role("button", name="Step back")


def scroll_to(page: Page, x: int) -> None:
    """Scroll the wall, and wait until it hangs the artwork that is there."""
    page.evaluate(
        f"""() => new Promise((resolve) => {{
            {SCROLL_LEFT} = {x};
            requestAnimationFrame(() => requestAnimationFrame(resolve));
        }})"""
    )
