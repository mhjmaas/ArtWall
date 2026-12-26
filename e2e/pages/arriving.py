"""Browser test helpers for a picture to add that is on its way to the Frame."""

from __future__ import annotations

from playwright.sync_api import Locator, Page

from pages.adding import Shown

HOLD = """() => {
    const held = [];
    window.letGo = () => {
        Blob.prototype.arrayBuffer = read;
        HTMLImageElement.prototype.decode = decode;
        held.splice(0).forEach((go) => go());
    };
    const read = Blob.prototype.arrayBuffer;
    const decode = HTMLImageElement.prototype.decode;
    const hold = (real) => function () {
        return new Promise((done) => held.push(() => done(real.call(this))));
    };
    if (%s) Blob.prototype.arrayBuffer = hold(read);
    else HTMLImageElement.prototype.decode = hold(decode);
}"""


def hold_reading(page: Page) -> None:
    """Have the browser wait before it reads anything of a file."""
    page.evaluate(HOLD % "true")


def hold_drawing(page: Page) -> None:
    """Have the browser know the size of a picture, but not draw it yet."""
    page.evaluate(HOLD % "false")


def let_go(page: Page) -> None:
    """Let the browser go on with what is held."""
    page.evaluate("window.letGo()")


def window_in_mat(page: Shown) -> Locator:
    """Return the empty window in the mat, which has the shape of the picture."""
    return page.locator(".mat-window")


def daylight(page: Shown) -> Locator:
    """Return the light that passes over the mat."""
    return page.locator(".mat-daylight")


def shape_of(part: Locator) -> float:
    """Return how many times as wide as high something is."""
    box = part.bounding_box()
    assert box
    return box["width"] / box["height"]
