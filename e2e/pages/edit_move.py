"""Browser test helpers for what moves when the form or the lookup opens or closes."""

from __future__ import annotations

from collections.abc import Callable

from playwright.sync_api import Page

# The browser fixture leaves out motion, and tests of it ask for it.
MOVING = {"reduced_motion": "no-preference"}

# Holds the next move still once it is ready, to look at it.
HOLD_MOVE = """() => {
    const start = Document.prototype.startViewTransition;
    document.startViewTransition = (change) => {
        delete document.startViewTransition;
        const move = start.call(document, change);
        window.grown = undefined;
        window.held = move.ready.then(() => document.getAnimations()
            .filter((motion) =>
                motion.effect?.pseudoElement?.startsWith('::view-transition'))
            .map((motion) => {
                window.grown ??= parseFloat(document.documentElement.style
                    .getPropertyValue('--card-grows-down'));
                motion.pause();
                return [motion.effect.pseudoElement, motion.animationName];
            }));
        return move;
    };
}"""

LET_GO = "() => document.getAnimations().forEach((motion) => motion.finish())"


def watched_move(page: Page, action: Callable[[], object]) -> dict[str, set[str]]:
    """Do something and tell how each part of the move that follows moves."""
    page.evaluate(HOLD_MOVE)
    action()
    page.wait_for_function("window.held !== undefined")
    motions: list[tuple[str, str]] = page.evaluate("window.held")
    page.evaluate("delete window.held")
    page.evaluate(LET_GO)
    wait_until_still(page)
    parts: dict[str, set[str]] = {}
    for part, name in motions:
        parts.setdefault(part.removeprefix("::view-transition-"), set()).add(name)
    return parts


def moved_down(page: Page) -> float:
    """Return how far the buttons under the label go down with the card."""
    distance: float = page.evaluate("window.grown")
    return distance


def wait_until_still(page: Page) -> None:
    """Wait until nothing makes room or comes back."""
    page.wait_for_function("document.documentElement.dataset.edit === undefined")


def press_together(page: Page, *names: str) -> None:
    """Press buttons in one go, before the browser shows a frame, as Playwright
    cannot."""
    page.evaluate(
        """(names) => names
            .map((name) => [...document.querySelectorAll('button')]
                .find((one) => (one.ariaLabel ?? one.textContent) === name))
            .forEach((button) => button.click())""",
        names,
    )
