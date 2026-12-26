"""Browser test helpers for the place on the wall."""

from __future__ import annotations

from typing import Any

from playwright.sync_api import Frame, Page

FIRST_VISIBLE = """() => {
    const link = [...document.querySelectorAll('#wall [data-artwork-id]')].find((link) => {
        const box = link.getBoundingClientRect();
        return box.left + box.width / 2 >= 0;
    });
    const box = link.getBoundingClientRect();
    return [link.ariaLabel.split(',')[0], box.left / box.width];
}"""


def scroll_to(page: Page | Frame, x: int) -> list[Any]:
    """Scroll the wall and return its first visible artwork and the offset in it."""
    page.evaluate(f"document.querySelector('.wall-scroller').scrollLeft = {x}")
    page.wait_for_function(
        """() => [...document.querySelectorAll('[data-empty-place]')].every((place) =>
            place.getBoundingClientRect().left > window.innerWidth)"""
    )
    # The address is written once the wall rests.
    page.wait_for_function("history.state?.anchor?.position > 0")
    first: list[Any] = page.evaluate(FIRST_VISIBLE)
    return first


def expect_anchor(page: Page | Frame, anchor: list[Any]) -> None:
    """Wait until an artwork is as far across the screen's left edge as before."""
    page.wait_for_function(
        """([title, share]) => {
            const link = [...document.querySelectorAll('#wall [data-artwork-id]')]
                .find((link) => link.ariaLabel.startsWith(`${title},`));
            const box = link?.getBoundingClientRect();
            return box && Math.abs(box.left / box.width - share) < 0.01;
        }""",
        arg=anchor,
    )
