"""Two entries of a list that show the same name, in Settings."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, expect

from pages.lists import field, names, opened_lists, question, show


def test_each_of_two_tags_with_one_name_is_changed_by_itself(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The starter tag “harbour” is called so in Dutch, and a user has a tag “haven”."""
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        page.request.post("/api/lists/tags", data={"name": "haven"})
        page.request.put("/api/language", data={"language": "nl"})
        page.reload()
        show(page, "Tags")
        both = names(page, "Tags").get_by_role("button").filter(has_text="haven")
        expect(both).to_have_count(2)

        both.last.click()
        expect(both.last).to_have_attribute("aria-pressed", "true")
        expect(both.first).to_have_attribute("aria-pressed", "false")
        field(page, "What belongs here").fill("Only ours.")
        field(page, "What belongs here").blur()
        both.first.click()
        expect(field(page, "What belongs here")).not_to_have_value("Only ours.")
        both.last.click()
        expect(field(page, "What belongs here")).to_have_value("Only ours.")

        page.get_by_role("button", name="Remove this tag").click()
        question(page).get_by_role("button", name="Remove").click()

        expect(both).to_have_count(1)
        page.request.put("/api/language", data={"language": "en"})
        found = page.request.get("/api/lists").json()["tags"]
        assert "harbour" in {one["name"] for one in found}
