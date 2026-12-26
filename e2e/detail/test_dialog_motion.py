"""Motion of the shared confirmation dialog and its backdrop."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, Locator, Page, expect

from pages.detail import label_of, opened_artwork
from pages.starting_over import ask_to_start_over, open_start_over
from pages.setup import opened_setup


def animation_names(dialog: Locator) -> dict[str, str]:
    return dialog.evaluate(
        """element => ({
            dialog: getComputedStyle(element).animationName,
            backdrop: getComputedStyle(element, '::backdrop').animationName,
        })"""
    )


def expect_animated(dialog: Locator) -> None:
    dialog.evaluate(
        """element => {
            if (getComputedStyle(element).animationName === 'none') {
                return new Promise(resolve =>
                    element.addEventListener('animationstart', resolve, { once: true })
                );
            }
        }"""
    )
    names = animation_names(dialog)
    assert names["dialog"] != "none"
    assert names["backdrop"] != "none"


def expect_fading_out(page: Page) -> None:
    page.wait_for_function(
        """() => {
            const dialog = document.querySelector('dialog[open]');
            if (!dialog) return false;
            const opacity = Number(getComputedStyle(dialog).opacity);
            const backdrop = Number(getComputedStyle(dialog, '::backdrop').opacity);
            return opacity > 0.05 && opacity < 0.95
                && backdrop > 0.05 && backdrop < 0.95;
        }"""
    )


def test_delete_dialog_animates_in_and_out(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_artwork(
        browser, art_root, tmp_path / "data", reduced_motion="no-preference"
    ) as page:
        page.add_style_tag(content=":root { --duration-dialog: 500ms; }")
        label = label_of(page)
        label.get_by_role("button", name="File details").click()
        label.get_by_role("button", name="Delete", exact=True).click()
        dialog = page.get_by_role("alertdialog")
        expect(dialog).to_be_visible()
        expect_animated(dialog)

        dialog.get_by_role("button", name="Keep artwork").click()
        expect_animated(dialog)
        expect_fading_out(page)
        expect(dialog).to_have_count(0)


def test_start_over_dialog_uses_the_same_motion(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        page.emulate_media(reduced_motion="no-preference")
        page.add_style_tag(content=":root { --duration-dialog: 500ms; }")
        open_start_over(page)
        dialog = ask_to_start_over(page)
        expect(dialog).to_be_visible()
        expect_animated(dialog)

        page.keyboard.press("Escape")
        expect_animated(dialog)
        expect_fading_out(page)
        expect(dialog).to_have_count(0)
