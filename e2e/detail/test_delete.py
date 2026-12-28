"""Browser coverage for deleting an artwork from its file details."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, Route, expect

from pages.detail import label_of, opened_artwork
from pages.wall import artwork_link, wait_for_artwork
from support.told import refusal


def test_delete_work_from_file_details(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    image = art_root / "Albums" / "Sunset_One.jpg"
    with opened_artwork(browser, art_root, tmp_path / "data") as page:
        label = label_of(page)
        label.get_by_role("button", name="File details").click()
        delete = label.get_by_role("button", name="Delete", exact=True)
        label_box = label.bounding_box()
        delete_box = delete.bounding_box()
        assert label_box and delete_box
        assert delete_box["x"] > label_box["x"] + label_box["width"] / 2
        delete.click()

        question = page.get_by_role("alertdialog")
        expect(question).to_be_visible()
        expect(question.get_by_role("button", name="Keep artwork")).to_be_focused()
        question.get_by_role("button", name="Delete", exact=True).click()

        wait_for_artwork(page)
        expect(artwork_link(page, "Sunset One")).to_have_count(0)
        assert not image.exists()


def test_delete_can_be_cancelled(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    image = art_root / "Albums" / "Sunset_One.jpg"
    with opened_artwork(browser, art_root, tmp_path / "data") as page:
        label = label_of(page)
        label.get_by_role("button", name="File details").click()
        delete = label.get_by_role("button", name="Delete", exact=True)
        delete.click()
        question = page.get_by_role("alertdialog")
        question.get_by_role("button", name="Keep artwork").click()

        expect(question).to_have_count(0)
        expect(delete).to_be_focused()
        assert image.exists()


def test_delete_failure_keeps_the_artwork_and_reports_the_problem(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    image = art_root / "Albums" / "Sunset_One.jpg"
    with opened_artwork(browser, art_root, tmp_path / "data") as page:
        label = label_of(page)
        label.get_by_role("button", name="File details").click()
        label.get_by_role("button", name="Delete", exact=True).click()

        def fail_delete(route: Route) -> None:
            if route.request.method == "DELETE":
                route.fulfill(status=409, json=refusal("artwork-changed"))
            else:
                route.continue_()

        page.route("**/api/art/*", fail_delete)
        page.get_by_role("alertdialog").get_by_role(
            "button", name="Delete", exact=True
        ).click()

        expect(label.get_by_role("alert")).to_contain_text(
            "The artwork or its files changed, so nothing was deleted."
        )
        expect(label.get_by_role("heading", name="Sunset One", level=1)).to_be_visible()
        assert image.exists()


def test_delete_whole_work_with_multiple_places(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    image = art_root / "Albums" / "Sunset_One.jpg"
    copy = art_root / "Copies" / "Sunset_One.jpg"
    copy.parent.mkdir()
    copy.write_bytes(image.read_bytes())
    with opened_artwork(browser, art_root, tmp_path / "data") as page:
        label = label_of(page)
        label.get_by_role("button", name="File details").click()
        expect(label.get_by_text("Copies/Sunset_One.jpg")).to_be_visible()
        label.get_by_role("button", name="Delete", exact=True).click()

        question = page.get_by_role("alertdialog")
        expect(question).to_contain_text("Albums/Sunset_One.jpg")
        expect(question).to_contain_text("Copies/Sunset_One.jpg")
        question.get_by_role("button", name="Delete", exact=True).click()

        wait_for_artwork(page)
        expect(artwork_link(page, "Sunset One")).to_have_count(0)
        assert not image.exists()
        assert not copy.exists()
