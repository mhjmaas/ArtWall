"""Browser test helpers for a connection that is slow, or that drops, while a picture is
added."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from playwright.sync_api import Locator, Page, Route, expect

from pages.adding import Shown, add_button

SENDING = "**/api/pictures-to-add?*"
PREVIEW = "**/api/pictures-to-add/*/preview"
SAVING = "**/api/pictures-to-add/*/save"


@contextmanager
def slowly(page: Page, bytes_a_second: int) -> Iterator[None]:
    """Send this slowly, and then as fast as before."""
    network = page.context.new_cdp_session(page)
    network.send("Network.enable")

    def limit(upload: int) -> None:
        network.send(
            "Network.emulateNetworkConditions",
            {
                "offline": False,
                "latency": 0,
                "downloadThroughput": -1,
                "uploadThroughput": upload,
            },
        )

    limit(bytes_a_second)
    try:
        yield
    finally:
        limit(-1)


class Dropped:
    """A connection over which no picture arrives, for as long as it stays so."""

    def __init__(self, page: Page) -> None:
        self.tries = 0
        self._page = page
        page.route(SENDING, self._drop)

    def _drop(self, route: Route) -> None:
        self.tries += 1
        route.abort()

    def come_back(self) -> None:
        """Let pictures arrive again."""
        self._page.unroute(SENDING, self._drop)


def pass_time_until(page: Page, there: Locator) -> None:
    """Let the pauses between the tries go by, until something shows. The page needs
    page.clock.install() for it."""
    for _ in range(60):
        if there.is_visible():
            break
        page.clock.run_for(1_000)
    expect(there).to_be_visible()


def progress(page: Shown) -> Locator:
    """Return what the foot or the ledge says while saving waits for the picture."""
    return page.locator(".adding-progress")


def keep_editing(page: Shown) -> Locator:
    """Return the button that goes back to the form meanwhile."""
    return page.get_by_role("button", name="Keep editing")


def expect_not_added(page: Shown, words: str = "Not added yet.") -> None:
    """Wait until the page says that it was not added, and offers to try again."""
    expect(page.get_by_text(words, exact=True)).to_be_visible()
    expect(add_button(page)).to_have_text("Try again")
