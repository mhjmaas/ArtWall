"""Browser test helpers for the foot of a card, with what finishes the work in it."""

from __future__ import annotations

from playwright.sync_api import Locator, Page


def foot(page: Page) -> Locator:
    """Return the foot of the card on the page."""
    return page.locator(".card-foot")


def page_ledge(page: Page) -> Locator:
    """Return the ledge, on any page."""
    return page.locator(".ledge")


def place_of(part: Locator) -> dict[str, float]:
    """Return where something is on the screen."""
    place = part.bounding_box()
    assert place
    return {**place, "bottom": place["y"] + place["height"]}


def wait_until_asked_over_foot(page: Page) -> None:
    """Wait until the open question covers the foot from side to side."""
    page.wait_for_function(
        """() => {
            const [asked, foot] = ['.question-dialog', '.card-foot']
                .map((one) => document.querySelector(one).getBoundingClientRect());
            return ['left', 'right', 'bottom']
                .every((side) => Math.abs(asked[side] - foot[side]) < 1);
        }"""
    )
