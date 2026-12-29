"""Browser coverage for how the Curator's page goes on to the next works."""

from __future__ import annotations

import base64
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, Page, Response, expect

from pages.curator_queue import (
    TOLD_BY_THE_TEST,
    an_order,
    curator_ready,
    now,
    progress,
    tell,
)
from support.fake_source import Museum
from support.told import told

LEAVING = "[data-leaving]"
# Tell a status, and hold every motion at its start once the page shows it. The words on
# the label wait for the next picture, and the works that are done may come before.
TELL_AND_HOLD = """async (status) => {
    window.tellQueue(status);
    const deadline = performance.now() + 3000;
    while (!document.querySelector(".queue-words[data-leaving]")) {
        if (performance.now() > deadline) throw new Error("Nothing leaves");
        await new Promise(requestAnimationFrame);
    }
    for (const motion of document.getAnimations()) {
        motion.pause();
        motion.currentTime = 0;
    }
}"""
# Those that end, unlike the ring beside what the Curator does.
MOTIONS = """() => document.getAnimations().filter(
    ({ effect }) => effect.getComputedTiming().iterations === 1).length"""


def work_named(name: str) -> dict[str, Any]:
    names = {"title": name, "title_language": "en", "artist": None}
    return {"id": f"{name}.jpg", **names}


def step(title: str) -> dict[str, Any]:
    return {"told": told("picture-looked-at", title=title), "failed": False}


def busy(name: str, *steps: str) -> dict[str, Any]:
    taken = [step(title) for title in steps]
    work = work_named(name)
    return {**work, "steps": taken, "doing": None, "minutes": 0}


def finished(name: str) -> dict[str, Any]:
    notes = {"notes": None, "notes_language": None, "artwalls_notes": []}
    return {**work_named(name), "style": "Baroque", "status": "curated", **notes}


def is_picture_of(name: str) -> Callable[[Response], bool]:
    """Tell the large picture of a work, which has no size in its address."""
    address = base64.urlsafe_b64encode(f"{name}.jpg".encode()).decode().rstrip("=")
    return lambda answer: answer.url.endswith(f"/thumbnail?id=~{address}")


@contextmanager
def page_told(
    browser: Browser, art_root: Path, data_dir: Path, museum: Museum, motion: str
) -> Iterator[tuple[Page, dict[str, Any]]]:
    """The Curator's page, which hears only what the test tells, and a status without
    works to tell. No work has a picture, so nothing waits for one."""
    with curator_ready(browser, art_root, data_dir, museum) as (page, _):
        status = page.request.get("/api/curator/queue").json()
        counts = {**status["counts"], "waiting": 9}
        page.emulate_media(reduced_motion=motion)  # type: ignore[arg-type]
        page.add_init_script(TOLD_BY_THE_TEST)
        page.goto("/curator", wait_until="domcontentloaded")
        yield page, {**status, "state": "working", "of": 9, "counts": counts}


def titles(page: Page) -> list[str]:
    return progress(page).get_by_role("listitem").locator("b").all_text_contents()


def test_a_work_that_is_done_stays_until_the_next_one_is_there(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with page_told(browser, art_root, tmp_path / "data", museum, "reduce") as (
        page,
        status,
    ):
        title = now(page).get_by_role("heading", level=2)
        others = now(page).get_by_role("listitem").filter(has=page.locator("img"))
        tell(page, {**status, "busy": [busy("One"), busy("Two")]})
        expect(title).to_have_text("One")

        page.evaluate(
            """(status) => {
                window.seen = [];
                new MutationObserver(() => {
                    const also = document.querySelector(".queue-also");
                    window.seen.push(also !== null);
                }).observe(document.body, { childList: true, subtree: true });
                window.tellQueue(status);
            }""",
            {**status, "busy": [busy("Two")], "finished": [finished("One")]},
        )
        expect(progress(page).get_by_role("list", name="Just done")).to_contain_text(
            "One"
        )
        after = {"busy": [busy("Two"), busy("Three")], "finished": [finished("One")]}
        tell(page, {**status, **after})

        expect(title).to_have_text("Two")
        expect(others).to_have_count(1)
        expect(others).to_contain_text("Three")
        assert all(page.evaluate("window.seen"))


def test_a_work_that_is_translated_stays_until_the_next_one_is_there(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """Nothing waits to be curated then, but the rest of the order does."""
    data = tmp_path / "data"
    with page_told(browser, art_root, data, museum, "reduce") as (page, status):
        title = now(page).get_by_role("heading", level=2)
        waiting = {**status["counts"], "waiting": 0}
        order = {**status, "counts": waiting, **an_order(works=9, done=0, to_do=9)}
        first = {**busy("One"), "is_translation": True}
        tell(page, {**order, "busy": [first]})
        expect(title).to_have_text("One")
        expect(progress(page)).to_contain_text("0 of 9 works")

        done = {**finished("One"), "is_translated": True}
        after = {**order, **an_order(works=9, done=1, to_do=8), "finished": [done]}
        tell(page, {**after, "busy": []})
        expect(progress(page)).to_contain_text("1 of 9 works")
        expect(now(page)).to_contain_text("Now translating")
        expect(title).to_have_text("One")
        tell(page, {**after, "busy": [{**busy("Two"), "is_translation": True}]})

        expect(title).to_have_text("Two")


def test_the_page_goes_on_from_the_names_of_an_order_to_its_works(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    data, motion = tmp_path / "data", "no-preference"
    with page_told(browser, art_root, data, museum, motion) as (page, status):
        names = an_order(works=9, done=0, to_do=9, step="names", names=4, names_done=1)
        tell(page, {**status, **names})
        title = now(page).get_by_role("heading", level=2)
        expect(title).to_have_text("Names of artists and lists")

        works = an_order(works=9, done=0, to_do=9)
        tell(page, {**status, **works, "busy": [busy("One")]})

        expect(title).to_have_text("One")
        expect(page.locator(LEAVING)).to_have_count(0)
        expect(now(page)).to_have_count(1)


def test_without_a_next_work_the_page_makes_room(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with page_told(browser, art_root, tmp_path / "data", museum, "reduce") as (
        page,
        status,
    ):
        tell(page, {**status, "busy": [busy("One"), busy("Two")]})
        expect(now(page).get_by_text("Also at work")).to_be_visible()

        tell(page, {**status, "busy": [busy("Two")], "finished": [finished("One")]})

        expect(now(page).get_by_role("heading", level=2)).to_have_text("Two")
        expect(now(page).get_by_text("Also at work")).to_have_count(0)


@pytest.mark.parametrize("motion", ["no-preference", "reduce"])
def test_works_come_and_go_as_in_a_queue(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum, motion: str
) -> None:
    with page_told(browser, art_root, tmp_path / "data", museum, motion) as (
        page,
        status,
    ):
        done = [finished(name) for name in ("D", "C", "B", "A")]
        first = {"busy": [busy("One"), busy("Two"), busy("Three")], "finished": done}
        # The page tries the picture of the next work ahead, so nothing waits for it later.
        with page.expect_response(is_picture_of("Two")):
            tell(page, {**status, **first})
        expect(now(page).get_by_role("heading", level=2)).to_have_text("One")
        # Nothing moves when the page opens.
        assert page.evaluate(MOTIONS) == 0
        assert page.locator(LEAVING).count() == 0

        after = {
            "busy": [busy("Two"), busy("Three"), busy("Four")],
            "finished": [finished("One"), *done[:3]],
        }
        if motion == "reduce":
            tell(page, {**status, **after})
            expect(now(page).get_by_role("heading", level=2)).to_have_text("Two")
            assert page.locator(f"li{LEAVING}, .queue-words{LEAVING}").count() == 0
            assert titles(page) == ["One", "D", "C", "B"]
            # The last picture only waited for the next one.
            expect(page.locator(LEAVING)).to_have_count(0)
            return
        page.evaluate(TELL_AND_HOLD, {**status, **after})

        # Those that stay start where they were, and new ones at the ends.
        rows = page.evaluate(
            """() => Object.fromEntries(["queue-done", "queue-also ul"].map((list) => [
                list, [...document.querySelectorAll(`.${list} > li`)].map((row) => [
                    row.querySelector("b").textContent,
                    Math.round(new DOMMatrix(getComputedStyle(row).transform).f
                        + Number.parseFloat(getComputedStyle(row).translate
                            .split(" ")[1] ?? "0")),
                    Number(getComputedStyle(row).opacity),
                    row.inert,
                ])]))"""
        )
        new, *stay, old = rows["queue-done"]
        assert (new[0], new[2], old[0], old[3]) == ("One", 0, "A", True)
        assert new[1] < 0
        assert all(row[1] == new[1] and row[2] == 1 for row in stay)
        up, fresh, leaving = rows["queue-also ul"]
        assert (up[0], fresh[0], leaving[0]) == ("Three", "Four", "Two")
        assert up[1] == fresh[1] > 0
        assert (fresh[2], leaving[2], leaving[3]) == (0, 1, True)
        # The last picture and words are still there, and out of reach.
        expect(page.locator(f".queue-picture > {LEAVING}")).to_have_count(1)
        expect(page.locator(f".queue-words{LEAVING}")).to_contain_text("One")
        expect(now(page).get_by_role("heading", level=2)).to_have_text("Two")

        page.evaluate("document.getAnimations().forEach((motion) => motion.play())")
        expect(page.locator(LEAVING)).to_have_count(0)
        assert titles(page) == ["One", "D", "C", "B"]


def test_a_work_that_faded_in_leaves_from_full_view(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    motion = "no-preference"
    with page_told(browser, art_root, tmp_path / "data", museum, motion) as (
        page,
        status,
    ):
        tell(page, {**status, "busy": [busy("One")]})
        expect(now(page).get_by_role("heading", level=2)).to_have_text("One")
        for name in ("Two", "Three"):
            page.evaluate(TELL_AND_HOLD, {**status, "busy": [busy(name)]})

            seen = page.locator(f".queue-picture > {LEAVING}, .queue-words{LEAVING}")
            opacities = seen.evaluate_all(
                "(gone) => gone.map((one) => getComputedStyle(one).opacity)"
            )
            assert opacities == ["1", "1"]

            page.evaluate("document.getAnimations().forEach((one) => one.play())")
            expect(page.locator(LEAVING)).to_have_count(0)
            page.wait_for_function(f"({MOTIONS})() === 0")


def test_steps_stay_as_older_ones_leave(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with page_told(browser, art_root, tmp_path / "data", museum, "reduce") as (
        page,
        status,
    ):
        tell(page, {**status, "busy": [busy("One", "Read", "Search", "Search", "See")]})
        steps = now(page).get_by_role("list", name="Latest steps")
        steps.get_by_text("See").evaluate("(step) => { step.wasThere = true; }")

        tell(page, {**status, "busy": [busy("One", "Search", "Search", "See", "Save")]})

        expect(steps).to_contain_text("Save")
        expect(steps.get_by_role("listitem")).to_have_count(5)
        assert steps.get_by_text("See").evaluate("(step) => step.wasThere")


def test_a_work_that_was_curated_again_is_listed_once(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with page_told(browser, art_root, tmp_path / "data", museum, "reduce") as (
        page,
        status,
    ):
        again = [finished(name) for name in ("One", "Two", "One")]
        tell(page, {**status, "busy": [busy("Three")], "finished": again})

        expect(now(page).get_by_role("heading", level=2)).to_have_text("Three")
        assert titles(page) == ["One", "Two"]
