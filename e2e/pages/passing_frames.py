"""Browser test helpers for the shadows of frames that pass during a long wait."""

from __future__ import annotations

from playwright.sync_api import Locator, Page

# How far the shadows near the wall have come, in pixels.
PASSED = """(shadows) => new DOMMatrix(
    getComputedStyle(shadows.querySelector('[data-distance="near"]')).transform
).m41"""


def passing_frames(page: Page) -> Locator:
    """Return the shadows, which only the eye meets: they have no role or name."""
    return page.locator(".passing-frames")


def passed(page: Page) -> float:
    """Return how far the shadows have come. They move to the left."""
    distance: float = passing_frames(page).evaluate(PASSED)
    return distance
