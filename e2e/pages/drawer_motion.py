"""Browser test helpers for the drawer as it moves, with the art that makes room."""

from __future__ import annotations

from playwright.sync_api import Locator, Page, expect

from pages.rehang import MOTIONS

# So long that a test can look at the drawer and the art while they move.
SLOWLY = ":root { --duration-drawer: 400s; }"
PANEL = ".filter-drawer"
MOVING = f"""[
    ...document.querySelector('{PANEL}')?.getAnimations() ?? [],
    ...{MOTIONS},
]"""
# Where every artwork is that shows on the screen, by its place on the wall.
SHOWN = """() => Object.fromEntries(
    [...document.querySelectorAll('#wall [data-place]')]
        .map((link) => [link.dataset.place, link.getBoundingClientRect()])
        .filter(([, box]) => box.right > 0 && box.left < innerWidth)
        .map(([place, { left, top, width }]) => [place, [left, top, width]]))"""
Boxes = dict[str, list[float]]


def drawer_panel(page: Page) -> Locator:
    """Return the drawer also while it goes, when it is no region any more."""
    return page.locator(PANEL)


def drawer_top(page: Page) -> float:
    """Return how far the drawer's top is from the top of the screen now."""
    top: float = drawer_panel(page).evaluate("one => one.getBoundingClientRect().top")
    return top


def ledge_top(page: Page) -> float:
    """Return how far the ledge is from the top of the screen."""
    top: float = page.locator(".wall-ledge").evaluate(
        "one => one.getBoundingClientRect().top"
    )
    return top


def shown(page: Page) -> Boxes:
    """Return left, top, and width of the artworks on the screen, by their place."""
    boxes: Boxes = page.evaluate(SHOWN)
    return boxes


def middle_of(words: Locator) -> float:
    """Return how far the middle of words on the wall is from the top of the screen."""
    box = words.bounding_box()
    assert box is not None
    return box["y"] + box["height"] / 2


def opacities(works: Locator) -> list[float]:
    """Return how far each of these artworks has faded in now, from 0 to 1."""
    found: list[float] = works.evaluate_all(
        "all => all.map((one) => Number(getComputedStyle(one).opacity))"
    )
    return found


def move_slowly(page: Page) -> None:
    """Ask for motion, and have the drawer take long from now on."""
    page.emulate_media(reduced_motion="no-preference")
    page.add_style_tag(content=SLOWLY)


def hold_at(page: Page, share: float) -> None:
    """Hold the drawer and the art at this share of the time that they take."""
    page.evaluate(
        f"""(share) => {MOVING}.forEach((motion) => {{
            motion.pause();
            motion.currentTime = share * motion.effect.getComputedTiming().endTime;
        }})""",
        share,
    )


def arrive(page: Page) -> None:
    """Let the drawer and the art go to the end of their motion."""
    page.evaluate(f"() => {MOVING}.forEach((motion) => motion.finish())")
    expect(page.locator(f"{PANEL}[data-closing]")).to_have_count(0)


def motions(page: Page) -> int:
    """Return how many motions of the drawer and the art are under way."""
    count: int = page.evaluate(f"{MOVING}.length")
    return count
