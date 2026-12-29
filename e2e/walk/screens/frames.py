"""Sending an artwork to a Frame, and the Frames in Settings."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path

from playwright.sync_api import Page

from pages.frames import (
    address,
    button,
    choice,
    connection,
    frames_on,
    question_on_tv,
    swatch,
    tile,
)
from pages.send_panel import open_panel
from walk.place import Place, Stage, Visit
from walk.screens.artwork import OF_A_WORK, to_artwork
from walk.stages import stage

LIVING_ROOM, BEDROOM = "Living Room", "Guest Bedroom"


def _with_frames(
    *names: str,
) -> Callable[[Path], AbstractContextManager[Stage]]:
    """Return what runs an Artwall and a TV for each name, not connected yet."""

    @contextmanager
    def opened(tmp_path: Path) -> Iterator[Stage]:
        with frames_on(*names) as tvs, stage(tmp_path) as around:
            around.tvs = tvs
            yield around

    return opened


NO_FRAME = Place("no-frame", _with_frames(LIVING_ROOM), names=(LIVING_ROOM, *OF_A_WORK))
FRAMES = Place(
    "frames", _with_frames(LIVING_ROOM, BEDROOM), names=("QE50LS03FAUXXN", *OF_A_WORK)
)


def _connected(visit: Visit) -> Page:
    """Have Artwall know the TVs, as it does from the first screen on."""
    page = visit.page
    if not page.request.get("/api/frames").json()["frames"]:
        for tv in visit.stage.tvs:
            assert page.request.post("/api/frames", data={"address": tv.address}).ok
    return page


def _settings(visit: Visit) -> Page:
    page = visit.page
    page.goto("/setup/frames", wait_until="domcontentloaded")
    connection(page).wait_for()
    return page


@NO_FRAME.screen
def sending_without_a_frame(visit: Visit) -> None:
    open_panel(to_artwork(visit))


@NO_FRAME.screen
def first_frame(visit: Visit) -> None:
    _settings(visit)


@NO_FRAME.screen
def address_that_is_none(visit: Visit) -> None:
    page = _settings(visit)
    address(page).fill("a b")
    address(page).press("Enter")
    connection(page).get_by_text("such as").wait_for()


@NO_FRAME.screen
def nobody_at_the_address(visit: Visit) -> None:
    page = _settings(visit)
    address(page).fill("127.0.0.1:9")
    connection(page).get_by_text("Nothing answers").wait_for()


@NO_FRAME.screen
def tv_that_is_found(visit: Visit) -> None:
    page = _settings(visit)
    address(page).fill(visit.stage.tvs[0].address)
    connection(page).get_by_text("Found").wait_for()


@NO_FRAME.screen
def tv_that_refuses(visit: Visit) -> None:
    visit.stage.tvs[0].answer = "deny"
    tv_that_is_found(visit)
    button(visit.page, "Connect").click()
    button(visit.page, "Ask again").wait_for()


@NO_FRAME.screen
def tv_that_asks(visit: Visit) -> None:
    visit.stage.tvs[0].answer = "wait"
    tv_that_is_found(visit)
    visit.look_during("**/api/frames")
    button(visit.page, "Connect").click()
    question_on_tv(visit.page).wait_for()


@FRAMES.screen
def two_frames(visit: Visit) -> None:
    _connected(visit)
    to_artwork(visit)


@FRAMES.screen
def choosing_a_frame(visit: Visit) -> None:
    two_frames(visit)
    button(visit.page, "Choose another Frame").click()
    choice(visit.page).wait_for()


@FRAMES.screen_on_a_phone
def choosing_a_frame_on_a_phone(visit: Visit) -> None:
    choosing_a_frame(visit)


@FRAMES.screen
def mats(visit: Visit) -> None:
    two_frames(visit)
    button(visit.page, f"Send to {LIVING_ROOM}").click()
    swatch(visit.page, "Sage").wait_for()


@FRAMES.screen
def not_sent(visit: Visit) -> None:
    [tv, _] = visit.stage.tvs
    tv.refuses = {"send_image"}
    try:
        mats(visit)
        button(visit.page, "Send now").click()
        visit.page.get_by_role("alert").wait_for()
    finally:
        tv.refuses = set()


@FRAMES.screen
def sending(visit: Visit) -> None:
    mats(visit)
    visit.hold("**/send")
    button(visit.page, "Send now").click()
    button(visit.page, "Sending…").wait_for()


@FRAMES.screen
def sent(visit: Visit) -> None:
    mats(visit)
    button(visit.page, "Send now").click()
    visit.page.get_by_text(f"Now on the {LIVING_ROOM}").first.wait_for()


@FRAMES.screen
def frames_in_settings(visit: Visit) -> None:
    _connected(visit)
    page = _settings(visit)
    tile(page, BEDROOM).click()


@FRAMES.screen
def showing_a_work(visit: Visit) -> None:
    frames_in_settings(visit)
    button(visit.page, "Show a work").click()
    button(visit.page, "Take it off").wait_for()


@FRAMES.screen
def removing_a_frame(visit: Visit) -> None:
    frames_in_settings(visit)
    button(visit.page, f"Remove the {BEDROOM}").click()
    visit.page.get_by_role("alertdialog").wait_for()


@FRAMES.screen
def adding_a_frame(visit: Visit) -> None:
    _connected(visit)
    page = _settings(visit)
    button(page, "Add a Frame").click()
    tile(page, "New Frame").wait_for()


@FRAMES.screen
def adding_a_frame_that_is_there(visit: Visit) -> None:
    adding_a_frame(visit)
    address(visit.page).fill(visit.stage.tvs[0].address)
    connection(visit.page).get_by_text(f"It is your {LIVING_ROOM}").wait_for()


@FRAMES.screen
def frame_asleep(visit: Visit) -> None:
    _connected(visit)
    for tv in visit.stage.tvs:
        tv.power, tv.wakes = "standby", False
    page = _settings(visit)
    connection(page).get_by_text("asleep").wait_for()
