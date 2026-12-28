"""Two entries of a list that show the same name, in Settings."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, expect

from pages.lists import field, names, opened_lists, question


def test_each_of_two_tags_with_one_name_is_changed_by_itself(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The starter tag “harbour” is called so in Dutch, and a user has a tag “haven”."""
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        page.request.post("/api/lists/tags", data={"name": "haven"})
        page.request.put("/api/language", data={"language": "nl"})
        page.reload()
        lists = page.get_by_role("group", name="Lijsten")
        lists.get_by_role("button", name="Tags", exact=True).click()
        both = names(page, "Tags").get_by_role("button").filter(has_text="haven")
        expect(both).to_have_count(2)

        both.last.click()
        expect(both.last).to_have_attribute("aria-pressed", "true")
        expect(both.first).to_have_attribute("aria-pressed", "false")
        field(page, "Wat hier hoort").fill("Only ours.")
        field(page, "Wat hier hoort").blur()
        both.first.click()
        expect(field(page, "Wat hier hoort")).not_to_have_value("Only ours.")
        both.last.click()
        expect(field(page, "Wat hier hoort")).to_have_value("Only ours.")

        page.get_by_role("button", name="Deze tag verwijderen").click()
        question(page).get_by_role("button", name="Verwijderen").click()

        expect(both).to_have_count(1)
        page.request.put("/api/language", data={"language": "en"})
        found = page.request.get("/api/lists").json()["tags"]
        assert "harbour" in {one["name"] for one in found}
