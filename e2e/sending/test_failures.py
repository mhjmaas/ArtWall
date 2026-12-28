"""Browser coverage for sending that does not work: why, and what can be done."""

from __future__ import annotations

import re
import threading
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Route, expect

from pages.frames import (
    button,
    choice,
    frames_on,
    swatch,
    wall_with_frames,
)
from pages.send_panel import (
    SENT_MESSAGE,
    open_panel,
    tall_artwork,
    wait_until_held,
)
from pages.wall import artwork_link
from support.fake_frame import FakeFrame
from support.numbered_walls import wait_for_detail
from support.waiting import next_frames


def test_failed_send_keeps_the_mat_and_can_be_tried_again(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    """Pressing more than once sends once, and a failure loses nothing."""
    with tall_artwork(browser, tmp_path, tv) as page:
        held: list[Route] = []
        page.route("**/send", held.append)
        open_panel(page)
        swatch(page, "Sage").check()
        button(page, "Send now").dblclick()
        wait_until_held(page, held)
        expect(button(page, "Sending…")).to_have_attribute("aria-busy", "true")
        expect(swatch(page, "Navy")).to_be_disabled()
        button(page, "Sending…").click()
        next_frames(page)
        assert len(held) == 1

        why = {"code": "frame-too-slow", "values": {}}
        held[0].fulfill(status=502, json={"detail": why})
        expect(page.get_by_role("alert")).to_contain_text(
            "This Frame took too long It may still be busy."
        )
        expect(swatch(page, "Sage")).to_be_checked()
        assert page.get_by_text("Now on the").count() == 0

        button(page, "Try again").click()
        wait_until_held(page, held, 2)
        held[1].continue_()
        expect(page.get_by_text(SENT_MESSAGE)).to_be_visible()


@pytest.mark.parametrize(
    ("changes", "title", "way"),
    [
        ({"device_id": "uuid:other"}, "Another TV answers", "Check its address"),
        ({"power": "standby", "wakes": False}, "This Frame is asleep", None),
        ({"refuses": {"send_image"}}, "This Frame refused the work", None),
        ({"ignores_showing": True}, "does not show the work", None),
        ({"accepted": set(), "answer": "deny"}, "any more", "Connect it again"),
    ],
)
def test_each_failure_keeps_the_mat_and_says_what_to_do(
    browser: Browser,
    tmp_path: Path,
    tv: FakeFrame,
    changes: dict[str, object],
    title: str,
    way: str | None,
) -> None:
    with tall_artwork(browser, tmp_path, tv) as page:
        open_panel(page)
        swatch(page, "Navy").check()
        for name, value in changes.items():
            setattr(tv, name, value)

        button(page, "Send now").click()

        problem = page.get_by_role("alert")
        # Artwall first tries for a while to wake one that is asleep.
        expect(problem).to_contain_text(title, timeout=25_000)
        expect(swatch(page, "Navy")).to_be_checked()
        expect(button(page, "Try again")).to_be_visible()
        links = problem.get_by_role("button")
        expect(links).to_have_count(1 if way else 0)
        if way:
            button(page, way).click()
            expect(page.get_by_label("Address of the TV")).to_have_value(tv.address)
            page.get_by_role("link", name="Back to the artwork").click()
            expect(swatch(page, "Navy")).to_be_checked()


def test_a_failure_is_told_after_another_frame_was_chosen(
    browser: Browser, tmp_path: Path
) -> None:
    with (
        frames_on("Living Room Frame", "Bedroom Frame") as (living_room, bedroom),
        wall_with_frames(browser, tmp_path, living_room, bedroom) as page,
    ):
        living_room.upload_gate = threading.Event()
        living_room.refused_categories = {"MY-C0002", None}
        artwork_link(page, "Beach").click()
        wait_for_detail(page, "Beach")
        button(page, "Send to Living Room Frame").click()
        button(page, "Send now").click()
        button(page, "Cancel").click()
        button(page, "Choose another Frame").click()
        choice(page).get_by_role("button", name=re.compile("Bedroom")).click()
        expect(button(page, "Send to Bedroom Frame")).to_be_visible()

        living_room.upload_gate.set()

        expect(
            page.get_by_text("It was not sent to the Living Room Frame.")
        ).to_be_visible()
        button(page, "Send to Bedroom Frame").click()
        expect(button(page, "Send now")).to_be_visible()
