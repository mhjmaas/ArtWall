"""The starter lists in every language, and the page that their Dutch is read on."""

from __future__ import annotations

import re
from pathlib import Path

from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import starter_entries
from artwall.languages.offered import OFFERED

PAGES = Path(__file__).parents[3] / "docs" / "languages"
ROW = re.compile(r"\| ([^|*]+) \| \*\*([^|*]+)\*\* \| ([^|]+) \| [^|]+ \|")


def test_every_language_has_a_name_and_a_sentence_for_each() -> None:
    entries = starter_entries()
    assert [len(entries[name]) for name in ("style", "tag", "collection")] == [
        43,
        59,
        0,
    ]
    for one in (*entries["style"], *entries["tag"]):
        assert one.names.keys() == one.sentences.keys() == OFFERED.keys()
        assert all(one.names.values())
        assert all(sentence.endswith(".") for sentence in one.sentences.values())


def test_no_name_means_two_entries() -> None:
    """In any language, or files and forms would give the wrong one."""
    for entries in starter_entries().values():
        keys = [key for one in entries for key in {*map(name_key, one.names.values())}]
        assert len(set(keys)) == len(keys)


def test_they_are_as_the_page_of_the_language_has_them() -> None:
    page = (PAGES / "nl.md").read_text(encoding="utf-8")
    rows = {english: texts for english, *texts in ROW.findall(page)}
    entries = starter_entries()
    assert {
        one.id: [one.names["nl"], one.sentences["nl"]]
        for one in (*entries["style"], *entries["tag"])
    } == rows
