"""Browser coverage for the Curator's log in Artwall setup."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from playwright.sync_api import Browser, Page, expect

from artwall.curator.log import Entry
from pages.curator_log import (
    PANEL,
    entries,
    keep_tasks,
    log_switch,
    opened_log,
    task,
    tasks,
)
from pages.curator_model import setup_choice
from support.folder_walls import PHONE, TABLET

GIVEN = Entry(
    "Artwall gave the task",
    None,
    "Curate the artwork “Paul Signac - La Rochelle.jpg”.\nTools: find art",
)
SEARCHED = Entry(
    "Searched Wikidata for “La Rochelle”", 1.4, '{"sources": ["Wikidata"]}'
)
ANSWERED = Entry("The model answered", 9.8, "None of the three pictures is yours.")
OTHER = Entry("The model answered", 2.1, "A wave by Hagemeister.")


def test_the_log_is_off_until_it_is_switched_on(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_log(browser, art_root, tmp_path / "data") as page:
        navigation = page.get_by_role("navigation", name="Artwall setup")
        choices = navigation.get_by_role("listitem")
        expect(choices.nth(2)).to_contain_text("Styles, tags and collections")
        expect(choices.nth(3)).to_contain_text(PANEL)
        expect(choices.nth(3)).to_contain_text("Off")
        expect(page.get_by_role("heading", name="Curator’s log")).to_be_visible()
        expect(log_switch(page)).to_have_attribute("aria-checked", "false")
        expect(
            page.get_by_text("Off. Switch it on to find out why the Curator did")
        ).to_be_visible()
        expect(tasks(page)).to_have_count(0)

        log_switch(page).click()

        expect(log_switch(page)).to_have_attribute("aria-checked", "true")
        expect(
            page.get_by_text("Switching it off removes what it kept.")
        ).to_be_visible()
        expect(choices.nth(3)).to_contain_text("On, the last 50 tasks")
        expect(page.get_by_text("No tasks yet.")).to_be_visible()
        page.reload()
        setup_choice(page, PANEL).click()
        expect(log_switch(page)).to_have_attribute("aria-checked", "true")


def shows_one_task_in_full(page: Page) -> None:
    latest = task(page, "Die Welle")
    earlier = task(page, "La Rochelle")
    expect(latest).to_have_attribute("aria-pressed", "true")
    expect(tasks(page).get_by_role("button").first).to_contain_text("Die Welle")
    expect(entries(page)).to_have_count(1)
    expect(entries(page).first).to_contain_text("A wave by Hagemeister.")
    # Written a few seconds ago, which is still this minute or the one before.
    now = datetime.now().timestamp()
    minutes = {datetime.fromtimestamp(now - back).strftime("%H:%M") for back in (0, 60)}
    expect(earlier).to_contain_text(re.compile("|".join(minutes)))
    expect(earlier).to_contain_text("Unable to match, 18 seconds")

    earlier.click()

    expect(earlier).to_have_attribute("aria-pressed", "true")
    expect(entries(page)).to_have_count(3)
    given, searched, answered = entries(page).all()
    expect(given).to_contain_text("Artwall gave the task")
    expect(given).to_contain_text("Tools: find art")
    expect(searched).to_contain_text("Searched Wikidata for “La Rochelle”")
    expect(searched).to_contain_text("1.4 s")
    expect(answered).to_contain_text("None of the three pictures is yours.")


def test_the_tasks_are_listed_and_one_is_shown_in_full(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    data_dir = tmp_path / "data"
    keep_tasks(
        data_dir,
        ("La Rochelle", "Unable to match", [GIVEN, SEARCHED, ANSWERED]),
        ("Die Welle (Bewegte See)", "Done", [OTHER]),
    )
    with opened_log(browser, art_root, data_dir) as page:
        shows_one_task_in_full(page)


def test_on_a_phone_the_task_comes_below_the_list_and_a_tablet_has_room_for_both(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    for screen in (PHONE, TABLET):
        data_dir = tmp_path / f"data-{screen['width']}"
        keep_tasks(
            data_dir,
            ("La Rochelle", "Unable to match", [GIVEN, SEARCHED, ANSWERED]),
            ("Die Welle (Bewegte See)", "Done", [OTHER]),
        )
        with opened_log(browser, art_root, data_dir, screen) as page:
            shows_one_task_in_full(page)
            listed = tasks(page).bounding_box()
            shown = page.get_by_role("list", name="What happened").bounding_box()
            assert listed is not None and shown is not None
            if screen == PHONE:
                assert shown["y"] >= listed["y"] + listed["height"]
            else:
                assert shown["x"] >= listed["x"] + listed["width"]
            assert page.evaluate(
                "document.documentElement.scrollWidth <= window.innerWidth"
            )


def test_switching_the_log_off_removes_what_it_kept(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    data_dir = tmp_path / "data"
    keep_tasks(data_dir, ("La Rochelle", "Done", [ANSWERED]))
    with opened_log(browser, art_root, data_dir) as page:
        expect(task(page, "La Rochelle")).to_be_visible()

        log_switch(page).click()

        expect(log_switch(page)).to_have_attribute("aria-checked", "false")
        expect(tasks(page)).to_have_count(0)
        log_switch(page).click()
        expect(page.get_by_text("No tasks yet.")).to_be_visible()
        assert not list((data_dir / "curator_log").iterdir())


def test_a_task_of_less_than_a_second_says_so(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    data_dir = tmp_path / "data"
    keep_tasks(data_dir, ("La Rochelle", "Done", [ANSWERED]), seconds=0.3)
    with opened_log(browser, art_root, data_dir) as page:
        expect(task(page, "La Rochelle")).to_contain_text("Done, less than a second")
