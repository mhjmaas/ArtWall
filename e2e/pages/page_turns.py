"""Browser test helpers for the way from one page to another: what leaves, and what
comes in."""

from __future__ import annotations

from typing import TypedDict

from playwright.sync_api import Page

# The browser fixture leaves out motion, and tests of it ask for it.
MOVING = {"reduced_motion": "no-preference"}

# Notes how each motion that changes the page starts, right after the page started it.
WATCH = """() => {
    const start = Document.prototype.startViewTransition;
    window.turns = [];
    document.startViewTransition = (change) => {
        const move = start.call(document, change);
        const read = () => {
            const { turn, zoom } = document.documentElement.dataset;
            const motions = document.getAnimations();
            const ends = motions
                .filter(({ effect }) =>
                    effect.pseudoElement?.startsWith('::view-transition-old(turn-')
                    && effect.getKeyframes().at(-1).transform)
                .map(({ effect }) => new DOMMatrix(effect.getKeyframes().at(-1).transform));
            const come = motions.filter(({ id }) => id === 'hang')
                .map(({ effect }) => [effect.target, effect.getKeyframes()[0]]);
            turns.push({
                kind: turn !== undefined ? 'turn' : zoom !== undefined ? 'zoom' : null,
                aside: ends.map(({ m41 }) => m41).filter(Boolean),
                closed: ends.filter(({ m11 }) => m11 < 1).length,
                sunk: ends.filter(({ m42 }) => m42 > 0).length,
                coming: come.filter(([, { transform }]) => transform)
                    .map(([, { transform }]) => new DOMMatrix(transform).m41),
                painted: come.filter(([, { transform }]) => !transform)
                    .map(([{ dataset }]) => dataset.section),
            });
        };
        move.ready.then(() => {}).then(read);
        return move;
    };
}"""


class Turn(TypedDict):
    """How one motion started."""

    # "zoom" between the wall and an artwork, "turn" between other pages.
    kind: str | None
    # How far each artwork goes, and from how far each comes: less than 0 on the left.
    aside: list[float]
    coming: list[float]
    # How many pictures recede, and how many labels sink.
    closed: int
    sunk: int
    # The words on the wall that fade in, by their section.
    painted: list[str]


def watch_turns(page: Page) -> None:
    """Note every motion that changes the page from here on."""
    page.evaluate(WATCH)


def wait_for_turn(page: Page, count: int = 1) -> None:
    """Wait until this many motions have started. Until then a press reaches nothing,
    because the browser still takes its pictures."""
    page.wait_for_function("(count) => turns.length >= count", arg=count)


def turns(page: Page, count: int) -> list[Turn]:
    """Return the motions since then, once there are this many and nothing leaves."""
    wait_for_turn(page, count)
    page.wait_for_function(
        """() => {
            const { turn, zoom } = document.documentElement.dataset;
            return turn === undefined && zoom === undefined;
        }"""
    )
    found: list[Turn] = page.evaluate("turns")
    assert len(found) == count, found
    # Nothing is left that the next motion would take a picture of.
    assert page.locator("[data-leaves], [style*='view-transition-name']").count() == 0
    return found


def arrived(page: Page, selector: str) -> bool:
    """Tell whether a part of the page came in with a motion."""
    return page.locator(f"{selector}[data-arrives]").count() == 1
