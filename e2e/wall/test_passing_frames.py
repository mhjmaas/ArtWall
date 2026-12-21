"""Browser coverage for the shadows that pass while the first scan goes on."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest
from playwright.sync_api import Browser, expect

from pages.passing_frames import passed, passing_frames
from support.scan_events import FAKE_SCAN_EVENTS
from support.server import running_server
from support.waiting import next_frames, wait_until


@pytest.mark.parametrize("motion", ["no-preference", "reduce"])
def test_frames_pass_behind_the_words_during_the_first_scan(
    browser: Browser, tmp_path: Path, motion: Literal["no-preference", "reduce"]
) -> None:
    """Their shadows move while it lasts, or stand still with reduced motion."""
    (tmp_path / "art").mkdir()
    with running_server(tmp_path / "art", tmp_path / "data") as url:
        page = browser.new_page(base_url=url, reduced_motion=motion)
        page.add_init_script(FAKE_SCAN_EVENTS)
        page.goto("/", wait_until="domcontentloaded")
        page.get_by_text("This wall is still empty").wait_for()
        expect(passing_frames(page)).to_have_count(0)

        page.evaluate("tell({ status: 'scanning', scanned: 1240 })")
        expect(page.get_by_role("heading", name="Hanging your art")).to_be_visible()
        expect(passing_frames(page)).to_be_visible()
        if motion == "reduce":
            next_frames(page)
            assert passed(page) == 0
        else:
            wait_until(page, lambda: passed(page) < 0, "the shadows to move")

        page.evaluate("tell({ status: 'completed' })")
        expect(passing_frames(page)).to_have_count(0)
