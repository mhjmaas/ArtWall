"""Browser coverage for the first-time setup: opening it, the steps, and leaving."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Route, expect

from pages.first_setup import (
    first_visit,
    heading,
    pass_the_frame,
    pass_the_language,
    press,
    step_count,
    summary_row,
    way,
)
from pages.passing_frames import passing_frames
from pages.setup import holds, mark
from pages.wall import wait_for_artwork
from pages.wall_menu import menu, open_menu
from support.folder_walls import PHONE, TABLET
from support.server import running_server
from support.waiting import next_frames, released, wait_until


def test_a_first_visit_opens_the_setup_and_a_later_one_the_wall(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with first_visit(browser, art_root, tmp_path / "data") as page:
        expect(heading(page)).to_have_text("Which folders hold art?")
        expect(step_count(page)).to_have_text("Step 2 of 7")
        expect(page).to_have_url(re.compile(r"/first-setup$"))
        expect(
            page.get_by_text("Your art folder is chosen where Artwall")
        ).to_have_text(
            "Your art folder is chosen where Artwall is installed, not here."
            " Artwall does not change or move your files while scanning or editing"
            " details. You can explicitly delete a whole work from the app."
        )

        page.goto("/", wait_until="domcontentloaded")

        wait_for_artwork(page)
        expect(page.get_by_text("Which folders hold art?")).to_be_hidden()


def test_going_back_and_reloading_keep_the_step_and_the_choices(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with first_visit(browser, art_root, tmp_path / "data") as page:
        mark(page, "Albums", "Art")
        press(page, "Next")
        expect(heading(page)).to_have_text("Do you have a Frame TV?")
        expect(step_count(page)).to_have_text("Step 3 of 7")

        page.reload(wait_until="domcontentloaded")
        expect(heading(page)).to_have_text("Do you have a Frame TV?")
        press(page, "Back")

        expect(heading(page)).to_have_text("Which folders hold art?")
        art = holds(page, "Albums").get_by_role("button").filter(has_text="Art")
        expect(art.first).to_have_attribute("aria-pressed", "true")


def test_finishing_later_leads_to_the_wall_and_the_menu_goes_on_from_there(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with first_visit(browser, art_root, tmp_path / "data") as page:
        pass_the_frame(page)
        expect(heading(page)).to_have_text("Who does the work?")

        page.get_by_role("button", name="Finish later").click()

        wait_for_artwork(page)
        expect(page).to_have_url(re.compile(r"/$"))
        open_menu(page).get_by_role("link", name="Finish setting up").click()
        expect(heading(page)).to_have_text("Who does the work?")
        expect(step_count(page)).to_have_text("Step 4 of 7")


def test_without_a_model_it_starts_with_the_starter_lists_and_leads_to_the_wall(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with first_visit(browser, art_root, tmp_path / "data") as page:
        mark(page, "Albums", "Art")
        pass_the_frame(page)
        press(page, "Skip for now")
        expect(heading(page)).to_have_text("Where do details come from?")
        press(page, "Next")

        expect(heading(page)).to_have_text("How do you want to sort it?")
        expect(step_count(page)).to_have_text("Step 6 of 7")
        expect(
            page.get_by_text("Start with these styles and tags, and add your own")
        ).to_be_visible()
        expect(page.get_by_role("group", name="Lists")).to_be_visible()
        press(page, "Next")

        expect(heading(page)).to_have_text("Your wall is ready")
        expect(step_count(page)).to_have_text("Step 7 of 7")
        expect(summary_row(page, "Language")).to_contain_text("English")
        expect(summary_row(page, "Art")).to_contain_text("3 works")
        expect(summary_row(page, "Frame")).to_contain_text("Not connected")
        expect(summary_row(page, "Model")).to_contain_text("Not connected")
        expect(summary_row(page, "Lists")).to_contain_text("styles")
        expect(summary_row(page, "Sources")).to_contain_text("Wikidata")
        expect(
            page.get_by_text("Without a model, you can edit and look up details")
        ).to_be_visible()
        expect(
            page.get_by_text(
                "New art? Add it from the wall, or copy it into your art folder."
            )
        ).to_be_visible()
        page.get_by_role("button", name="Go to the wall").click()

        wait_for_artwork(page)
        open_menu(page)
        expect(menu(page).get_by_role("link", name="Settings")).to_be_visible()
        expect(menu(page).get_by_role("link", name="Finish setting up")).to_be_hidden()


# A first scan that has found this many pictures so far, and goes on.
FIRST_SCAN = {
    "scan_id": 1,
    "status": "scanning",
    "last_trigger": "startup",
    "error": None,
    "committed_at": None,
    "count": 0,
    "missing": 0,
    "missing_copies": 0,
    "snapshot": None,
    "scanned": 31402,
    "watch_error": None,
    "stale": False,
    "changing": False,
    "language": "en",
}


def still_scanning(route: Route) -> None:
    """Tell that the first scan goes on, and to ask again soon."""
    route.fulfill(
        headers={"Content-Type": "text/event-stream"},
        body=f"retry: 50\ndata: {json.dumps(FIRST_SCAN)}\n\n",
    )


def scanned(route: Route) -> None:
    """Tell that the first scan has ended."""
    done = {**FIRST_SCAN, "status": "completed", "committed_at": 1.0, "count": 3}
    route.fulfill(
        headers={"Content-Type": "text/event-stream"},
        body=f"retry: 50\ndata: {json.dumps({**done, 'scanned': 0})}\n\n",
    )


def test_the_folders_show_the_first_scan_and_offers_the_frame_meanwhile(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with running_server(art_root, tmp_path / "data", setup_finished=False) as url:
        page = browser.new_page(base_url=url)
        page.route("**/api/scan/events", still_scanning)
        page.goto("/", wait_until="domcontentloaded")
        # It goes on while the language is asked.
        pass_the_language(page)

        scan = page.get_by_role(
            "region", name="Artwall is looking through your pictures"
        )
        expect(scan).to_contain_text("31,402 pictures found")
        expect(scan).to_contain_text(
            "With 80,000 pictures, that takes about 15 minutes."
        )
        expect(way(page, "Next")).to_be_hidden()
        expect(passing_frames(page)).to_be_visible()
        scan.get_by_role("button", name="Connect your Frame meanwhile").click()
        expect(heading(page)).to_have_text("Do you have a Frame TV?")
        press(page, "Skip for now")
        expect(heading(page)).to_have_text("Who does the work?")
        press(page, "Skip for now")

        expect(heading(page)).to_have_text("Which folders hold art?")
        expect(scan).to_be_visible()
        page.unroute("**/api/scan/events")
        expect(holds(page, "Albums")).to_be_visible()
        expect(page.get_by_text("Artwall found 3 pictures.")).to_be_visible()
        expect(passing_frames(page)).to_have_count(0)
        press(page, "Next")
        expect(heading(page)).to_have_text("Do you have a Frame TV?")


def test_the_model_meanwhile_leads_back_to_the_folders_after_the_scan_ended(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with running_server(art_root, tmp_path / "data", setup_finished=False) as url:
        page = browser.new_page(base_url=url)
        page.route("**/api/scan/events", still_scanning)
        page.goto("/", wait_until="domcontentloaded")
        pass_the_language(page)
        page.get_by_role("button", name="Connect your Frame meanwhile").click()
        press(page, "Skip for now")
        expect(heading(page)).to_have_text("Who does the work?")
        # Over the other route, not in its place: without any, a request can slip past
        # to the server, whose events never finish.
        page.route("**/api/scan/events", scanned)
        with page.expect_event(
            "requestfinished", lambda request: "/api/scan/events" in request.url
        ):
            pass
        next_frames(page)

        press(page, "Skip for now")

        expect(heading(page)).to_have_text("Which folders hold art?")
        expect(holds(page, "Albums")).to_be_visible()


def test_the_steps_work_with_the_keyboard(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with first_visit(browser, art_root, tmp_path / "data") as page:
        expect(heading(page)).to_have_text("Which folders hold art?")
        stepped = page.request.put("/api/first-setup/step", data={"step": "ready"})
        assert stepped.ok, stepped.text()
        page.reload(wait_until="domcontentloaded")
        expect(heading(page)).to_have_text("Your wall is ready")

        change = page.get_by_role("button", name="Change Model")
        for _ in range(30):
            if change.evaluate("button => button === document.activeElement"):
                break
            page.keyboard.press("Tab")
        page.keyboard.press("Enter")

        expect(heading(page)).to_have_text("Who does the work?")
        way(page, "Back").focus()
        page.keyboard.press("Enter")
        expect(heading(page)).to_have_text("Do you have a Frame TV?")


@pytest.mark.parametrize("screen", [PHONE, TABLET], ids=["phone", "tablet"])
def test_on_phones_and_tablets_each_step_fits(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with first_visit(browser, art_root, tmp_path / "data", screen) as page:
        for asked in (
            "Which folders hold art?",
            "Do you have a Frame TV?",
            "Who does the work?",
            "Where do details come from?",
            "How do you want to sort it?",
            "Your wall is ready",
        ):
            expect(heading(page)).to_have_text(asked)
            expect(page.get_by_role("button", name="Finish later")).to_be_visible()
            width = page.evaluate("document.documentElement.scrollWidth")
            assert width <= screen["width"], asked
            if asked in ("Do you have a Frame TV?", "Who does the work?"):
                press(page, "Skip for now")
            elif asked != "Your wall is ready":
                press(page, "Next")
        if screen == PHONE:
            expect(page.get_by_text("Everything else counts as other")).to_be_hidden()
        more = page.get_by_text("You can change all of this later")
        expect(more).to_be_visible()
        expect(page.get_by_role("button", name="Go to the wall")).to_be_in_viewport()


def test_a_late_answer_does_not_bring_back_an_earlier_step(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The steps are saved one after the other, in the order of the presses."""
    with first_visit(browser, art_root, tmp_path / "data") as page:
        expect(heading(page)).to_have_text("Which folders hold art?")
        held: list[Route] = []
        page.route("**/api/first-setup/step", held.append)
        press(page, "Next")
        expect(heading(page)).to_have_text("Do you have a Frame TV?")
        press(page, "Skip for now")
        expect(heading(page)).to_have_text("Who does the work?")
        wait_until(page, lambda: bool(held), "the first step to be saved")
        next_frames(page)
        assert [route.request.post_data_json for route in held] == [{"step": "frame"}]

        released(page, held[0])
        expect(heading(page)).to_have_text("Who does the work?")
        wait_until(page, lambda: len(held) == 2, "the second step to be saved")
        released(page, held[1])
        expect(heading(page)).to_have_text("Who does the work?")

        page.reload(wait_until="domcontentloaded")
        expect(heading(page)).to_have_text("Who does the work?")
