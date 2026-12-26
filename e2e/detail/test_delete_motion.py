"""The wall transition used when an artwork is deleted."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser

from pages.detail import label_of, opened_artwork
from pages.wall import wait_for_artwork


def test_delete_zooms_out_to_the_wall(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_artwork(
        browser, art_root, tmp_path / "data", reduced_motion="no-preference"
    ) as page:
        label = label_of(page)
        label.get_by_role("button", name="File details").click()
        label.get_by_role("button", name="Delete", exact=True).click()
        page.get_by_role("alertdialog").get_by_role(
            "button", name="Delete", exact=True
        ).click()

        page.wait_for_function("document.documentElement.dataset.zoom === 'out'")
        wait_for_artwork(page)
