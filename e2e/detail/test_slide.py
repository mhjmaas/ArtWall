"""Browser coverage for the slide between artworks on the detail page."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from playwright.sync_api import Browser, Page

from support.numbered_walls import numbered_wall, piece_id, wait_for_detail

DESKTOP = {"width": 1440, "height": 900}
PHONE = {"width": 390, "height": 844}
# The browser fixture leaves out motion, and these tests are about it.
MOVING = {"reduced_motion": "no-preference"}

# Long enough to look at the slide while it is on its way.
SLOW = "3s"


@dataclass
class Slide:
    """What took part in a slide, by content hash and by the label's parts."""

    glided: set[str]
    left: dict[str, str]
    arrived: dict[str, str]
    faded: dict[str, str]


def hash_of(tmp_path: Path, number: int) -> str:
    """Return the content hash of a numbered artwork."""
    return piece_id(tmp_path, number).removeprefix("sha256:")


def open_slowly(page: Page, number: int) -> None:
    """Open a numbered artwork from the wall, with slides that take their time."""
    page.get_by_role("link", name=f"Piece {number:03d}").first.click()
    wait_for_detail(page, f"Piece {number:03d}")
    page.evaluate(
        f"document.documentElement.style.setProperty('--duration-slide', '{SLOW}')"
    )


def watched_slide(page: Page, key: str) -> Slide:
    """Press a key and tell what moves in the slide that follows."""
    page.keyboard.press(key)
    page.wait_for_function(
        """() => document.getAnimations().some((motion) =>
            motion.effect?.pseudoElement?.startsWith('::view-transition'))"""
    )
    motions: list[dict[str, str]] = page.evaluate(
        """() => document.getAnimations()
            .filter((motion) => motion.effect?.pseudoElement)
            .map((motion) => ({
                part: motion.effect.pseudoElement,
                name: motion.animationName,
            }))"""
    )
    olds: dict[str, str] = {}
    news: dict[str, str] = {}
    for motion in motions:
        kind, _, rest = motion["part"].removeprefix("::view-transition-").partition("(")
        place = rest.removesuffix(")").rsplit(":", 1)[-1]
        if kind == "old":
            olds[place] = motion["name"]
        elif kind == "new":
            news[place] = motion["name"]
    both = olds.keys() & news.keys()
    labels = {"detail-label", "detail-actions"}
    faded = {f"{place} old": olds[place] for place in both & labels}
    faded |= {f"{place} new": news[place] for place in both & labels}
    return Slide(
        glided=both - labels,
        left={place: name for place, name in olds.items() if place not in both},
        arrived={place: name for place, name in news.items() if place not in both},
        faded=faded,
    )


def wait_until_still(page: Page) -> None:
    """Wait until no slide is on its way."""
    page.wait_for_function("document.documentElement.dataset.slide === undefined")


def test_next_slides_the_row_along_and_fades_the_label(
    browser: Browser, tmp_path: Path
) -> None:
    """The artwork beside glides into the middle, and the label fades meanwhile."""
    with numbered_wall(browser, tmp_path, 12, viewport=DESKTOP, **MOVING) as page:
        open_slowly(page, 3)

        slide = watched_slide(page, "ArrowRight")
        wait_for_detail(page, "Piece 004")
        two, three, four, five = (hash_of(tmp_path, number) for number in range(2, 6))
        assert slide.glided == {three, four}
        assert slide.left == {two: "slide-out-before"}
        assert slide.arrived == {five: "slide-in-after"}
        assert slide.faded == {
            "detail-label old": "label-away",
            "detail-label new": "label-back",
            "detail-actions old": "label-away",
            "detail-actions new": "label-back",
        }
        # The rest of the page keeps working while the slide is on its way.
        page.get_by_role("button", name="Previous artwork").click()
        wait_for_detail(page, "Piece 003")
        wait_until_still(page)


def test_previous_slides_the_other_way_on_a_phone(
    browser: Browser, tmp_path: Path
) -> None:
    """Without artworks beside, the one in the middle makes way for the next."""
    with numbered_wall(browser, tmp_path, 12, viewport=PHONE, **MOVING) as page:
        open_slowly(page, 3)

        slide = watched_slide(page, "ArrowLeft")
        wait_for_detail(page, "Piece 002")
        assert slide.glided == set()
        assert slide.left == {hash_of(tmp_path, 3): "slide-out-after"}
        assert slide.arrived == {hash_of(tmp_path, 2): "slide-in-before"}
        wait_until_still(page)


def test_a_step_during_a_slide_ends_on_the_right_artwork(
    browser: Browser, tmp_path: Path
) -> None:
    """Steps that follow each other quickly each go on by one artwork."""
    with numbered_wall(browser, tmp_path, 12, viewport=DESKTOP, **MOVING) as page:
        open_slowly(page, 3)

        page.keyboard.press("ArrowRight")
        wait_for_detail(page, "Piece 004")
        page.keyboard.press("ArrowRight")
        wait_for_detail(page, "Piece 005")
        wait_until_still(page)
        assert page.locator(".detail-position").inner_text() == "6 of 12"


def test_steps_happen_at_once_without_slides(
    browser: Browser, tmp_path: Path
) -> None:
    """Reduced motion, or a browser that cannot slide, steps without moving."""
    with numbered_wall(
        browser, tmp_path, 12, viewport=DESKTOP, reduced_motion="reduce"
    ) as page:
        open_slowly(page, 3)
        page.evaluate(
            """() => {
                const slide = document.startViewTransition.bind(document);
                window.slides = 0;
                document.startViewTransition = (...options) => {
                    window.slides += 1;
                    return slide(...options);
                };
            }"""
        )
        page.keyboard.press("ArrowRight")
        wait_for_detail(page, "Piece 004")
        assert page.evaluate("window.slides") == 0

        page.emulate_media(reduced_motion="no-preference")
        page.evaluate("document.startViewTransition = undefined")
        page.keyboard.press("ArrowRight")
        wait_for_detail(page, "Piece 005")
        wait_until_still(page)
