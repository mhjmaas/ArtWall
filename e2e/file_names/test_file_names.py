"""Browser coverage for reading the artist, title, and year from file names."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Locator, Page, Route, expect

from pages.first_setup import first_visit
from pages.language import speak, words_in
from pages.setup import folder_row, opened_setup
from support.files import hang_paintings, make_image
from support.folder_walls import PHONE
from support.told import refusal


def switch(page: Page) -> Locator:
    """Return the check box that switches it."""
    return page.get_by_role(
        "checkbox", name="Read the artist, title and year from file names"
    )


def first_painting(page: Page) -> dict[str, Any]:
    """Return the first work in the Paintings folder, as the server has it."""
    page_of_art = page.request.get("/api/art?folder=Paintings").json()
    work: dict[str, Any] = page_of_art["items"][0]
    return work


def test_the_first_time_setup_shows_that_it_was_switched_on(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    hang_paintings(art_root)

    with first_visit(browser, art_root, tmp_path / "data") as page:
        expect(switch(page)).to_be_checked()
        expect(
            page.get_by_text(
                "20 of your 23 pictures have names like"
                " “Paul Klee - Garden 000 (1901).png”."
            )
        ).to_be_visible()
        assert first_painting(page)["artist"] == "Paul Klee"

        switch(page).uncheck()
        expect(switch(page)).not_to_be_checked()
        page.reload(wait_until="domcontentloaded")

        expect(switch(page)).to_be_visible()
        expect(switch(page)).not_to_be_checked()


def test_switching_it_on_in_artwall_setup_reads_the_names(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    hang_paintings(art_root, 1)

    with opened_setup(browser, art_root, tmp_path / "data", PHONE) as page:
        expect(switch(page)).not_to_be_checked()
        expect(page.get_by_text("1 of your 4 pictures has a name like")).to_be_visible()
        assert first_painting(page)["title"] == "Paul Klee Garden 000 (1901)"

        switch(page).focus()
        with page.expect_response("**/api/file-names"):
            page.keyboard.press("Space")

        expect(switch(page)).to_be_checked()
        work = first_painting(page)
        assert (work["title"], work["artist"], work["year"]) == (
            "Garden 000",
            "Paul Klee",
            1901,
        )


def test_without_such_names_it_shows_what_they_look_like(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    make_image(art_root / "Albums" / "01 - Sunrise.png", (1, 2, 3))

    with opened_setup(browser, art_root, tmp_path / "data") as page:
        expect(
            page.get_by_text(
                "For names like “Gustav Klimt - The Kiss (1908).jpg”. None of your"
                " pictures has one yet."
            )
        ).to_be_visible()


def test_a_switch_that_could_not_be_saved_goes_back_and_says_so(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    def refuse(route: Route) -> None:
        if route.request.method == "PUT":
            route.fulfill(status=500, json=refusal("own-disk-full"))
        else:
            route.continue_()

    with opened_setup(browser, art_root, tmp_path / "data") as page:
        page.route("**/api/file-names", refuse)
        switch(page).click()

        expect(page.get_by_role("alert")).to_have_text(
            "This could not be changed. Artwall’s own disk is almost full. Make room on"
            " the disk where Artwall keeps its catalog, and try again."
        )
        expect(switch(page)).not_to_be_checked()
        expect(folder_row(page, "Albums")).to_be_visible()


def test_when_it_does_not_load_it_can_be_tried_again(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        page.route(
            "**/api/file-names",
            lambda route: route.fulfill(status=500, json=refusal("own-disk-full")),
        )
        page.reload()
        problem = page.get_by_role("alert").filter(has_text="reads file names")
        expect(problem).to_contain_text("Artwall’s own disk is almost full.")

        page.unroute("**/api/file-names")
        problem.get_by_role("button", name="Try again").click()

        expect(switch(page)).to_be_visible()
        expect(problem).to_have_count(0)


def test_in_dutch_no_english_is_left(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    hang_paintings(art_root, 1)
    count = "van je 4 afbeeldingen heeft een naam zoals “Paul Klee - Garden 000 (1901)"
    detail = f"1 {count}.png”. Wat je zelf invult, gaat altijd voor."

    with opened_setup(browser, art_root, tmp_path / "data") as page:
        speak(page, "nl")
        page.reload(wait_until="domcontentloaded")
        row = page.locator(".pick-row")
        read = page.get_by_role("checkbox")

        expect(read).to_be_visible()
        name = "De kunstenaar, de titel en het jaar uit bestandsnamen lezen"
        assert words_in(row) == {name, detail}
        read.check()
        expect(row).to_contain_text(
            f"{detail} Als je dit uitzet, blijft wat er gelezen is."
        )
        page.route("**/api/file-names", lambda route: route.fulfill(status=500))
        read.click()
        expect(page.get_by_role("alert")).to_have_text(
            "Dit kon niet worden veranderd. Het verzoek is mislukt (500)."
        )
