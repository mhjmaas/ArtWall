"""Browser test helpers for the Curator's log in Artwall setup, and the tasks it
keeps, which a test writes into the data directory before the server starts."""

from __future__ import annotations

import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Browser, Locator, Page

from artwall.curator.log import CuratorLog, Entry, LoggedTask
from pages.curator_model import setup_choice
from pages.setup import opened_setup
from support.folder_walls import DESKTOP

PANEL = "Curator’s log"


def keep_tasks(
    data_dir: Path, *tasks: tuple[str, str, list[Entry]], seconds: float = 18
) -> None:
    """Switch the log on, and keep tasks by title, result, and entries, the last
    one the latest, each taking the seconds given."""
    log = CuratorLog(data_dir)
    log.switch(True)
    now = time.time()
    for number, (title, result, entries) in enumerate(tasks):
        log.keep(
            LoggedTask(
                id=uuid.uuid4().hex,
                started_at=now - len(tasks) + number,
                title=title,
                result=result,
                seconds=seconds,
                entries=tuple(entries),
            )
        )


@contextmanager
def opened_log(
    browser: Browser,
    art_root: Path,
    data_dir: Path,
    screen: dict[str, int] = DESKTOP,
) -> Iterator[Page]:
    """Open the Curator's log in Artwall setup of a fresh server."""
    with opened_setup(browser, art_root, data_dir, screen) as page:
        setup_choice(page, PANEL).click()
        log_switch(page).wait_for()
        yield page


def log_switch(page: Page) -> Locator:
    """Return the switch that keeps the log, or removes it."""
    return page.get_by_role("switch", name="Keep a detailed log")


def tasks(page: Page) -> Locator:
    """Return the list of the kept tasks."""
    return page.get_by_role("list", name="Tasks")


def task(page: Page, title: str) -> Locator:
    """Return the button of a kept task, by the artwork or task it names."""
    return tasks(page).get_by_role("button").filter(has_text=title)


def entries(page: Page) -> Locator:
    """Return the entries of the task that is shown in full."""
    return page.get_by_role("list", name="What happened").get_by_role("listitem")
