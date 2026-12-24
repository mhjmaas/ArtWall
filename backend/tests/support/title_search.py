"""Test helpers for what Artwall searches the sources for by itself."""

from __future__ import annotations

from support.by_artist import ARTIST
from support.fake_source import Museum
from support.fake_wikidata import Wikidata, item_id, name, text_value, work
from support.paintings import as_file, brushwork

ENGRAVER = "Q88"


def hang(wikidata: Wikidata, number: int, title: str, picture: int) -> None:
    """Have Wikidata know a print by the engraver, with one of the paintings on it."""
    wikidata.items[ENGRAVER] = name("Robert Havell")
    file = f"Print {number}.jpg"
    wikidata.items[f"Q{100 + number}"] = work(
        {"en": title}, P170=[item_id(ENGRAVER)], P18=[text_value(file)]
    )
    wikidata.pictures[file] = as_file(brushwork(picture).resize((250, 188)))


def searches(wikidata: Wikidata) -> list[str]:
    """Return the words of the searches, without the kinds of art."""
    return [
        one["query"]["srsearch"][0].partition(" haswbstatement")[0]
        for one in wikidata.requests
        if "srsearch" in one["query"]
    ]


def searches_in(museum: Museum) -> list[str]:
    """Return the words of the searches in a museum."""
    return [one["query"]["q"][0] for one in museum.requests if one["path"] == "/search"]


def find_by_name(wikidata: Wikidata) -> None:
    """Have Wikidata find the works by the name of the artist as well."""
    told = {"en": {"language": "en", "value": f"painting by {ARTIST}"}}
    for one in wikidata.items.values():
        one["descriptions"] = told
