"""Browser test helpers for the evening light behind a frame that moves."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from playwright.sync_api import Page

# Holds the next move still on its way, and measures the frame and its light there.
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
            const added = new DOMMatrix(picture?.transform ?? 'none');
            const layerOf = (name) =>
                parseInt(styleOf(`group(${name})`).zIndex) || 0;
            return {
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


def assert_light_goes_along(
    page: Page, move: str, action: Callable[[], object], share: float = 0.2
) -> list[float]:
    """Do something that moves the frame, and check on the way that its light is
    right behind it. Return the middle and the width of the frame there."""
    page.evaluate(HOLD_ON_THE_WAY, [move, share])
    action()
    page.wait_for_function("window.onTheWay !== undefined")
    seen: dict[str, list[float]] = page.evaluate("window.onTheWay")
    page.evaluate("delete window.onTheWay")
    page.evaluate(LET_GO)
    page.wait_for_function(f"document.documentElement.dataset.{move} === undefined")
    behind, before = seen["layers"]
    assert behind < before
    assert seen["light"] == pytest.approx(seen["frame"], abs=1)
    return seen["frame"]
