"""Browser test helpers for what goes along with a frame that moves: the evening
light behind it, and the red dot beside it."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from playwright.sync_api import Page

# Holds the next move still on its way, and measures the frame, its light, and its
# dot there. The dot is measured from the lower right corner of the frame.
# The light reaches past the frame as framed-picture.css says.
HOLD_ON_THE_WAY = """([move, share]) => {
    const start = Document.prototype.startViewTransition;
    document.startViewTransition = (change) => {
        delete document.startViewTransition;
        const transition = start.call(document, change);
        window.onTheWay = transition.ready.then(() => {
            for (const motion of document.getAnimations()) {
                if (motion.effect?.pseudoElement?.startsWith('::view-transition')) {
                    const { delay, duration } = motion.effect.getTiming();
                    motion.pause();
                    motion.currentTime = delay + duration * share;
                }
            }
            const styleOf = (part) => getComputedStyle(
                document.documentElement, `::view-transition-${part}`);
            const shown = (name) => {
                const { transform, width, height } = styleOf(`group(${name})`);
                const place = new DOMMatrix(transform);
                const size = [parseFloat(width), parseFloat(height)];
                return { x: place.e, y: place.f, width: size[0], height: size[1] };
            };
            const frame = shown(`${move}-artwork`);
            const light = shown(`${move}-light`);
            // What the zoom adds to the place of the light on the detail page.
            const picture = ['new', 'old']
                .map((side) => styleOf(`${side}(${move}-light)`))
                .find(({ transform }) => transform && transform !== 'none');
            const dot = shown(`${move}-dot`);
            const added = new DOMMatrix(picture?.transform ?? 'none');
            const layerOf = (name) =>
                parseInt(styleOf(`group(${name})`).zIndex) || 0;
            return {
                dot: [
                    dot.x - frame.x - frame.width,
                    dot.y - frame.y - frame.height,
                    dot.width,
                ],
                layers: [layerOf(`${move}-light`), layerOf(`${move}-artwork`)],
                frame: [
                    frame.x + frame.width / 2,
                    frame.y + frame.height / 2,
                    frame.width,
                ],
                light: [
                    light.x + light.width / 2 + added.e,
                    light.y + light.height * 0.8 / 1.46 + added.f,
                    light.width * added.a / 1.24,
                ],
            };
        });
        return transition;
    };
}"""

LET_GO = "() => document.getAnimations().forEach((motion) => motion.finish())"


def seen_on_the_way(
    page: Page, move: str, action: Callable[[], object]
) -> dict[str, list[float]]:
    """Do something that moves the frame, and measure what is on the way with it."""
    page.evaluate(HOLD_ON_THE_WAY, [move, 0.2])
    action()
    page.wait_for_function("window.onTheWay !== undefined")
    seen: dict[str, list[float]] = page.evaluate("window.onTheWay")
    page.evaluate("delete window.onTheWay")
    page.evaluate(LET_GO)
    page.wait_for_function(f"document.documentElement.dataset.{move} === undefined")
    return seen


def assert_light_goes_along(
    page: Page, move: str, action: Callable[[], object]
) -> list[float]:
    """Do something that moves the frame, and check on the way that its light is
    right behind it. Return the middle and the width of the frame there."""
    seen = seen_on_the_way(page, move, action)
    behind, before = seen["layers"]
    assert behind < before
    assert seen["light"] == pytest.approx(seen["frame"], abs=1)
    return seen["frame"]


def assert_dot_goes_along(page: Page, move: str, action: Callable[[], object]) -> None:
    """Do something that moves the frame, and check on the way that its dot is beside
    its lower right corner, as far off as on the wall or on the page."""
    across, down, width = seen_on_the_way(page, move, action)["dot"]
    assert width == pytest.approx(13, abs=0.5)
    # 3 to 12 pixels off and 2 to 4 higher, and the browser rounds to whole pixels.
    assert 2 <= across <= 13
    assert -18 <= down <= -14
