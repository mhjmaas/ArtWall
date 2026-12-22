"""Test helpers for the search that Artwall adds for the title of a work."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from support.by_artist import searching_like
from support.curating import curated, saving
from support.fake_wikidata import Wikidata, item_id, name, text_value, work
from support.paintings import as_file, brushwork
from support.scripted_model import Script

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


def answers_to(
    client: TestClient, scripts: list[Script], artwork: str, *words: str
) -> list[dict[str, Any]]:
    """Search with these words, one after the other, and return the answers."""
    script = Script([*(searching_like(artwork, one) for one in words), saving(artwork)])
    scripts.append(script)
    curated(client, artwork)
    return script.answers[: len(words)]
