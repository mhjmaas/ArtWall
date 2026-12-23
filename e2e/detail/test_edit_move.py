"""Browser coverage for the artworks making room for the form, and coming back."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.detail import label_of, wait_for_details
from pages.edit_form import button, form, text
from support.numbered_walls import numbered_wall, wait_for_detail, wait_for_zoom

DESKTOP = {"width": 1440, "height": 900}
PHONE = {"width": 390, "height": 844}
# The browser fixture leaves out motion, and these tests are about it.
MOVING = {"reduced_motion": "no-preference"}
# The label's button, for a work without an artist.
EDIT = "Add details"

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


def open_piece(page: Page, number: int) -> None:
    """Open a numbered artwork from the wall, and wait until it hangs still."""
    page.get_by_role("link", name=f"Piece {number:03d}").first.click()
    wait_for_detail(page, f"Piece {number:03d}")
    wait_for_zoom(page)
    wait_for_details(page)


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
    """Wait until no artwork makes room or comes back."""
    page.wait_for_function("document.documentElement.dataset.edit === undefined")


def test_the_artworks_beside_go_off_and_come_back(
    browser: Browser, tmp_path: Path
) -> None:
    """The neighbors leave at their own sides, while the artwork glides."""
    with numbered_wall(browser, tmp_path, 12, viewport=DESKTOP, **MOVING) as page:
        open_piece(page, 3)

        opening = watched_move(page, button(page, EDIT).click)
        assert opening["old(edit-previous)"] == {"edit-previous-away"}
        assert opening["old(edit-next)"] == {"edit-next-away"}
        assert {"old(edit-artwork)", "new(edit-artwork)"} <= opening.keys()
        assert "new(edit-previous)" not in opening
        expect(form(page)).to_be_focused()

        closing = watched_move(page, button(page, "Cancel").click)
        assert closing["new(edit-previous)"] == {"edit-previous-back"}
        assert closing["new(edit-next)"] == {"edit-next-back"}
        assert {"old(edit-artwork)", "new(edit-artwork)"} <= closing.keys()
        assert "old(edit-previous)" not in closing
        expect(button(page, EDIT)).to_be_focused()


def test_the_label_grows_into_the_form(browser: Browser, tmp_path: Path) -> None:
    """They are one card, and the buttons under it go along with its foot."""
    with numbered_wall(browser, tmp_path, 12, viewport=DESKTOP, **MOVING) as page:
        open_piece(page, 3)
        label = label_of(page).bounding_box()

        opening = watched_move(page, button(page, EDIT).click)
        assert opening["old(edit-card)"] == {"edit-fade-out"}
        assert opening["new(edit-card)"] == {"edit-fade-in"}
        assert opening["old(edit-actions)"] == {"edit-actions-away", "edit-fade-out"}
        grown = form(page).bounding_box()
        assert label and grown
        foot = grown["y"] + grown["height"] - label["y"] - label["height"]
        assert foot > 0
        assert moved_down(page) == pytest.approx(foot, abs=1)

        closing = watched_move(page, button(page, "Cancel").click)
        assert closing["old(edit-card)"] == {"edit-fade-out"}
        assert closing["new(edit-card)"] == {"edit-fade-in"}
        assert closing["new(edit-actions)"] == {"edit-actions-back", "edit-fade-in"}
        # They come back from where they went.
        assert moved_down(page) == pytest.approx(foot, abs=1)


def test_the_form_closes_while_the_lookup_is_beside_it(
    browser: Browser, tmp_path: Path
) -> None:
    """The lookup is no second card, which would stop the whole move."""
    with numbered_wall(browser, tmp_path, 12, viewport=DESKTOP, **MOVING) as page:
        open_piece(page, 3)
        button(page, EDIT).click()
        wait_until_still(page)
        button(page, "Look it up").click()
        page.get_by_role("region", name="Look it up").wait_for()

        closing = watched_move(page, button(page, "Cancel").click)
        assert closing["old(edit-card)"] == {"edit-fade-out"}
        assert closing["new(edit-card)"] == {"edit-fade-in"}


def test_the_ledge_works_while_the_card_grows(browser: Browser, tmp_path: Path) -> None:
    """Cancel can be pressed at once, and nothing passes over it on a phone."""
    with numbered_wall(browser, tmp_path, 12, viewport=PHONE, **MOVING) as page:
        open_piece(page, 3)
        page.evaluate(HOLD_MOVE)
        button(page, EDIT).click()
        page.wait_for_function("window.held !== undefined")
        page.evaluate("window.held")
        assert page.evaluate("document.documentElement.dataset.edit") == "open"
        button(page, "Cancel").click()
        expect(label_of(page)).to_be_visible()
        wait_until_still(page)


def test_edits_from_before_are_offered_in_front_of_the_card(
    browser: Browser, tmp_path: Path
) -> None:
    """The question opens with the form, and must not wait behind it."""
    with numbered_wall(browser, tmp_path, 12, viewport=DESKTOP, **MOVING) as page:
        open_piece(page, 3)
        button(page, EDIT).click()
        text(page, "Title").fill("Piece 003 again")
        wait_until_still(page)
        page.once("dialog", lambda dialog: dialog.accept())
        page.reload(wait_until="domcontentloaded")
        wait_for_details(page)

        opening = watched_move(page, button(page, EDIT).click)
        assert "new(edit-question)" in opening
        page.get_by_role("alertdialog", name="Go on with your changes?").wait_for()


def test_saving_brings_the_artworks_back(browser: Browser, tmp_path: Path) -> None:
    """The form that closes by itself moves them as Cancel does."""
    with numbered_wall(browser, tmp_path, 12, viewport=DESKTOP, **MOVING) as page:
        open_piece(page, 3)
        button(page, EDIT).click()
        text(page, "Title").fill("Piece 003 again")
        wait_until_still(page)

        closing = watched_move(page, button(page, "Save details").click)
        assert closing["new(edit-previous)"] == {"edit-previous-back"}
        wait_for_detail(page, "Piece 003 again")
        page.get_by_text("Details saved.").wait_for()


def test_only_the_artwork_moves_on_a_phone(browser: Browser, tmp_path: Path) -> None:
    """Nothing hangs beside it there."""
    with numbered_wall(browser, tmp_path, 12, viewport=PHONE, **MOVING) as page:
        open_piece(page, 3)
        opening = watched_move(page, button(page, EDIT).click)
        assert {"old(edit-artwork)", "new(edit-artwork)"} <= opening.keys()
        assert not [part for part in opening if "previous" in part or "next" in part]


def test_a_step_just_before_does_not_open_the_form_of_another_artwork(
    browser: Browser, tmp_path: Path
) -> None:
    """Both wait a frame, and the form would have the details of the one before."""
    with numbered_wall(browser, tmp_path, 12, viewport=DESKTOP, **MOVING) as page:
        open_piece(page, 3)
        # Both in one go, before the browser shows a frame, as Playwright cannot.
        page.evaluate(
            """(name) => {
                const named = (words) => [...document.querySelectorAll('button')]
                    .find((one) => (one.ariaLabel ?? one.textContent) === words);
                const edit = named(name);
                named('Next artwork').click();
                edit.click();
            }""",
            EDIT,
        )
        wait_for_detail(page, "Piece 004")
        wait_until_still(page)
        expect(label_of(page)).to_be_visible()
        expect(form(page)).to_have_count(0)


@pytest.mark.parametrize("without", ["motion", "view transitions"])
def test_the_form_opens_at_once_without_moves(
    browser: Browser, tmp_path: Path, without: str
) -> None:
    """Reduced motion, or a browser that cannot move them, only changes the page."""
    motion = "reduce" if without == "motion" else "no-preference"
    with numbered_wall(
        browser, tmp_path, 12, viewport=DESKTOP, reduced_motion=motion
    ) as page:
        open_piece(page, 3)
        page.evaluate(
            """(without) => {
                window.moves = 0;
                document.startViewTransition = without === 'motion'
                    ? () => { window.moves += 1; }
                    : undefined;
            }""",
            without,
        )
        button(page, EDIT).click()
        expect(form(page)).to_be_focused()
        button(page, "Cancel").click()
        expect(label_of(page)).to_be_visible()
        assert page.evaluate("window.moves") == 0
