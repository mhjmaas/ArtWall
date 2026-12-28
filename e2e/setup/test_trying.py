"""Browser coverage for watching the Curator try a few works, from the first-time
setup, which is where most users meet it."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image
from playwright.sync_api import Browser, Page, Route, expect

from pages.curator_notes import MATCH, UNCONFIRMED, WITHOUT_A_PICTURE
from pages.curator_queue import now, picture_in_frame, progress, showing_steps
from pages.first_setup import (
    first_visit_with_a_model,
    heading,
    ready_to_try,
    tried,
)
from support.fake_model import FakeModel
from support.fake_source import Museum
from support.files import make_image
from support.folder_walls import DESKTOP, PHONE, TABLET
from support.told import told

TITLE = "Watch it work"


def library(root: Path, count: int) -> Path:
    """An art root with this many works in one folder."""
    for number in range(count):
        make_image(root / "Rooms" / f"Room {number}.jpg", (number * 20, 90, 9))
    return root


def trying(page: Page, fake: FakeModel, count: int) -> None:
    """Let the Curator try the works, and stop it before it saves the first."""
    fake.script, fake.hold_before = MATCH, 1
    ready_to_try(page, fake)
    page.get_by_role("button", name=f"Try {count} works first").click()
    expect(heading(page)).to_have_text(TITLE)


@pytest.mark.parametrize(
    "screen", [DESKTOP, TABLET, PHONE], ids=["desktop", "tablet", "phone"]
)
def test_it_shows_what_the_curator_does_until_it_is_done(
    browser: Browser, tmp_path: Path, museum: Museum, screen: dict[str, int]
) -> None:
    art_root = library(tmp_path / "art", 14)
    with first_visit_with_a_model(
        browser, art_root, tmp_path / "data", museum, screen
    ) as (page, fake):
        trying(page, fake, 12)

        expect(now(page)).to_contain_text("Now looking at")
        steps = now(page).get_by_role("list", name="Latest steps")
        expect(steps).to_contain_text("Searched Museum for “Sunset One”")
        expect(steps.get_by_role("listitem").last).to_have_text(
            "Thinking about what to do next"
        )
        expect(progress(page)).to_contain_text("0 of 12 works done")
        strip = page.get_by_role("list", name="The works it tries")
        expect(strip.get_by_role("img")).to_have_count(12)
        expect(strip.get_by_role("img", name="waiting").first).to_be_visible()
        expect(page.get_by_text("You can leave this page.")).to_be_visible()
        expect(
            page.get_by_role("button", name="Continue with all 2 works")
        ).to_be_visible()
        width = page.evaluate("document.documentElement.scrollWidth")
        assert width <= screen["width"]

        fake.gate.set()

        expect(heading(page)).to_have_text("How did it do?")
        expect(tried(page)).to_have_count(12)


def test_with_few_works_it_tries_those_and_has_no_more_to_go_on_with(
    browser: Browser, tmp_path: Path, museum: Museum
) -> None:
    art_root = library(tmp_path / "art", 5)
    with first_visit_with_a_model(browser, art_root, tmp_path / "data", museum) as (
        page,
        fake,
    ):
        trying(page, fake, 5)
        expect(progress(page)).to_contain_text("0 of 5 works done")
        expect(page.get_by_text("before it does the rest")).to_be_hidden()
        expect(page.get_by_role("button", name="Continue with")).to_be_hidden()

        fake.gate.set()

        expect(tried(page)).to_have_count(5)
        expect(page.get_by_text("did with 5 works.")).to_be_visible()
        expect(page.get_by_role("button", name="Continue", exact=True)).to_be_enabled()


def test_a_long_comparison_tells_how_far_it_is_and_why_it_takes_long(
    browser: Browser, tmp_path: Path, museum: Museum
) -> None:
    art_root = library(tmp_path / "art", 5)
    with first_visit_with_a_model(browser, art_root, tmp_path / "data", museum) as (
        page,
        fake,
    ):
        trying(page, fake, 5)
        expect(now(page)).to_contain_text("Searched Museum")
        status = page.request.get("/api/curator/queue").json()
        status["busy"][0]["minutes"] = 2
        text = "Comparing your picture with works by Gustave Caillebotte"
        by = told("comparing-with-artist", artist="Gustave Caillebotte")
        showing_steps(page, status, [], {"told": by, "done": 120, "of": 245})
        # The Curator's own page tells it in the same way.
        for address in ("/first-setup", "/curator"):
            page.goto(address, wait_until="domcontentloaded")
            expect(now(page)).to_contain_text("Now looking at, for 2 minutes")
            expect(now(page)).to_contain_text(text)
            expect(now(page)).to_contain_text("120 of 245 pictures.")
            expect(now(page)).to_contain_text("That can take a few minutes.")


@pytest.mark.parametrize("address", ["/first-setup", "/curator"])
@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_the_page_stays_still_as_steps_come_and_older_ones_leave_at_the_top(
    browser: Browser,
    tmp_path: Path,
    museum: Museum,
    screen: dict[str, int],
    address: str,
) -> None:
    art_root = library(tmp_path / "art", 5)
    long_step = told("picture-looked-at", title="A title that takes some lines " * 4)
    comparing = {"told": told("comparing-with-web"), "done": 120, "of": 245}
    with first_visit_with_a_model(
        browser, art_root, tmp_path / "data", museum, screen
    ) as (page, fake):
        trying(page, fake, 5)
        expect(now(page)).to_contain_text("Searched Museum")
        status = page.request.get("/api/curator/queue").json()
        read = told("lists-read")

        heights = []
        for steps, doing in (
            ([], None),
            ([read], None),
            ([read, *[long_step] * 3], None),
            ([read, *[long_step] * 3], comparing),
        ):
            showing_steps(page, status, steps, doing)
            page.goto(address, wait_until="domcontentloaded")
            current = now(page).locator('[aria-current="step"]')
            expect(current).to_be_in_viewport(ratio=1)
            label = now(page).bounding_box()
            assert label
            heights.append(label["height"])

        assert max(heights) - min(heights) < 1
        room = now(page).locator(".queue-steps-room").bounding_box()
        first = now(page).get_by_text("Read the lists").bounding_box()
        counted = now(page).get_by_text("120 of 245 pictures.").bounding_box()
        title = now(page).get_by_role("heading", level=2).bounding_box()
        assert room and first and counted and title
        # Below the title and the artist, which a step never slides behind.
        assert room["y"] >= title["y"] + title["height"]
        assert first["y"] + first["height"] < room["y"]
        assert counted["y"] + counted["height"] <= room["y"] + room["height"]


def serve_thumbnails(page: Page, picture: bytes) -> None:
    """Have the page get this picture as every thumbnail, from its next visit on."""

    def answer(route: Route) -> None:
        route.fulfill(body=picture, content_type="image/png")

    page.unroute("**/api/art/thumbnail?*")
    page.route("**/api/art/thumbnail?*", answer)


@pytest.mark.parametrize("address", ["/first-setup", "/curator"])
def test_the_frame_has_the_shape_of_the_picture(
    browser: Browser, tmp_path: Path, museum: Museum, address: str
) -> None:
    art_root = library(tmp_path / "art", 5)
    with first_visit_with_a_model(browser, art_root, tmp_path / "data", museum) as (
        page,
        fake,
    ):
        trying(page, fake, 5)
        expect(now(page)).to_contain_text("Searched Museum")
        for width, height in ((1280, 720), (1000, 800), (800, 1200)):
            picture = BytesIO()
            Image.new("RGB", (width, height), (90, 60, 30)).save(picture, "PNG")
            serve_thumbnails(page, picture.getvalue())
            page.goto(address, wait_until="domcontentloaded")

            shown = picture_in_frame(page)

            ratio = shown["width"] / shown["height"]
            assert ratio == pytest.approx(width / height, abs=0.02)
            assert shown["aside"] == pytest.approx(shown["above"], abs=0.1)
            assert shown["height"] <= 360


@pytest.mark.parametrize("address", ["/first-setup", "/curator"])
def test_a_step_that_did_not_work_is_not_shown_as_done(
    browser: Browser, tmp_path: Path, museum: Museum, address: str
) -> None:
    art_root = library(tmp_path / "art", 5)
    worked, failed = "Read the lists", "Could not search Wikidata: It took too long."
    with first_visit_with_a_model(browser, art_root, tmp_path / "data", museum) as (
        page,
        fake,
    ):
        trying(page, fake, 5)
        expect(now(page)).to_contain_text("Searched Museum")
        status = page.request.get("/api/curator/queue").json()
        why = told("took-too-long")
        silent = told("source-not-searched", source="Wikidata", why=why)
        steps = [told("lists-read"), silent]
        showing_steps(page, status, steps, None, failed=[silent])
        page.goto(address, wait_until="domcontentloaded")

        latest = now(page).get_by_role("list", name="Latest steps")
        row = latest.get_by_role("listitem")
        # A check mark is a drawing in the box, which has no name of its own.
        expect(row.filter(has_text=worked).locator(".check-box svg")).to_have_count(1)
        expect(row.filter(has_text=failed).locator(".dash-box")).to_be_visible()
        expect(row.filter(has_text=failed).locator("svg")).to_have_count(0)


def test_when_the_model_stops_answering_it_says_so_and_goes_on(
    browser: Browser, tmp_path: Path, museum: Museum
) -> None:
    art_root = library(tmp_path / "art", 5)
    with first_visit_with_a_model(browser, art_root, tmp_path / "data", museum) as (
        page,
        fake,
    ):
        fake.script = MATCH
        ready_to_try(page, fake)
        fake.broken = "error"
        page.get_by_role("button", name="Try 5 works first").click()

        expect(page.get_by_text("The model does not answer")).to_be_visible()
        expect(page.get_by_text("nothing is skipped")).to_be_visible()
        expect(now(page)).to_contain_text("Stopped at")
        expect(progress(page)).to_contain_text("0 of 5 works done")

        fake.broken = None
        page.get_by_role("button", name="Try again now").click()

        expect(heading(page)).to_have_text("How did it do?")
        expect(tried(page)).to_have_count(5)


def test_a_tried_work_tells_that_no_picture_confirmed_its_match(
    browser: Browser, tmp_path: Path, museum: Museum
) -> None:
    make_image(tmp_path / "art" / "Rooms" / "Sunset One.jpg", (190, 80, 45))
    with first_visit_with_a_model(
        browser, tmp_path / "art", tmp_path / "data", museum, PHONE
    ) as (page, fake):
        museum.answers["/search"] = {"data": [WITHOUT_A_PICTURE]}
        fake.script = UNCONFIRMED
        ready_to_try(page, fake)
        page.get_by_role("button", name="Try 1 work first").click()

        expect(heading(page)).to_have_text("How did it do?")
        expect(
            tried(page).get_by_text("Match not confirmed", exact=True)
        ).to_be_visible()
        # The notes are one text here.
        expect(tried(page)).to_contain_text(
            "The museum lists this work. Match not confirmed: Museum gave no picture"
            " to compare."
        )
