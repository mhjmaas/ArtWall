"""Test helpers for what a work and its artist are called in the language of Artwall."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.curator.curating.matching.titles import LONGER_TITLE, OTHER_TITLE
from artwall.curator.curating.naming import elsewhere
from artwall.lookup.asking.client import SourceClient
from support.curating import curated, saving
from support.curator_runs import artwork_id, mark_folders, only_sources
from support.edit_requests import detail
from support.evidence import evidence_of
from support.fake_source import Answer, Museum
from support.fake_wikidata import Wikidata
from support.file_name_requests import switch
from support.lookup_requests import settings_with_pictures
from support.paintings import as_file, brushwork
from support.scripted_model import Script, Turn
from support.work_texts import stored_texts

Opened = Callable[[], AbstractContextManager[TestClient]]
"""Opens Artwall."""
NIGHT_WATCH = "Seascapes/Rembrandt - De Nachtwacht.jpg"
FARM = "Seascapes/Paul Signac - Boerderij in de sneeuw.jpg"
SEEROSEN = "Seascapes/Claude Monet - Seerosen.jpg"
UNNAMED = "Seascapes/IMG 2041.jpg"
# In this order, each has a picture of its own.
FILES = (NIGHT_WATCH, FARM, SEEROSEN, UNNAMED)
# Tells the title in English only, by the address of its pages.
CHICAGO = "https://www.artic.edu/artworks/{id}"
# Does not tell in which language its titles are.
ELSEWHERE = "https://museum.example/works/{id}"
TITLE_GIVEN = {"title": None, "title_language": None}


def set_up(client: TestClient, museum: Museum) -> None:
    """Use the museum of Chicago and Wikidata, and read the names of files."""
    mark_folders(client)
    only_sources(client)
    add_source(client, museum, "Chicago", CHICAGO)
    allow_wikidata(client)
    switch(client, on=True)


def allow_wikidata(client: TestClient, on: bool = True) -> None:
    switch_source(client, "Wikidata", on=on)


def fail(wikidata: Wikidata, patch: pytest.MonkeyPatch, how: str) -> None:
    """Have Wikidata answer with errors, or later than the names of a work can wait."""
    if how == "broken":
        wikidata.broken = True
        return
    patch.setattr(elsewhere, "SECONDS_FOR_NAMES", 0.05)
    ask = SourceClient.fetch

    async def slowly(*asked: Any, **how_to: Any) -> object:
        await asyncio.sleep(0.2)
        return await ask(*asked, **how_to)

    patch.setattr(SourceClient, "fetch", slowly)


def switch_source(client: TestClient, name: str, *, on: bool) -> None:
    sources = client.get("/api/sources").json()["sources"]
    [source] = [one["id"] for one in sources if one["name"] == name]
    answer = client.put(f"/api/sources/{source}/enabled", json={"enabled": on})
    assert answer.status_code == 200, answer.text


def add_source(
    client: TestClient, museum: Museum, name: str, link: str, path: str = "search"
) -> None:
    """Add a source that answers from a path of the museum, and links to pages."""
    settings = settings_with_pictures(museum, name=name)
    settings["search_address"] = f"{museum.base}/{path}?q={{query}}"
    settings["fields"] = {**settings["fields"], "link": link}
    answer = client.post("/api/sources", json=settings)
    assert answer.status_code == 201, answer.text


def a_work(title: str, artist: str, number: int = 1) -> dict[str, Any]:
    """Return a work as the museum tells it."""
    return {
        "id": number,
        "title": title,
        "artist_title": artist,
        "date_start": 1900,
        "image_id": f"{number}/work",
    }


def show_work(museum: Museum, path: str, number: int = 1) -> None:
    """Have the museum show the picture of a work of the user with one of its own."""
    picture = as_file(brushwork(FILES.index(path)).resize((640, 480)))
    museum.answers[f"/pictures/{number}/work.jpg"] = Answer(
        picture, headers={"Content-Type": "image/jpeg"}
    )


def result_of(script: Script, source: str) -> str:
    """Return the reference of the first result of a source, among those that Artwall
    gathered before it asked the model."""
    results = evidence_of(script)
    [first, *_] = [
        one["reference"]
        for one in (*results.get("recognized", ()), *results.get("results", ()))
        if one["source"] == source
    ]
    return str(first)


def matching(source: str, **given: Any) -> Turn:
    """A turn that saves the result of a source as the same work."""

    def calls(script: Script) -> Any:
        turn = saving(
            verdict="the same work",
            result=result_of(script, source),
            notes="Gevonden.",
            **{**TITLE_GIVEN, **given},
        )
        assert callable(turn)
        return turn(script)

    return calls


def no_match(**given: Any) -> Turn:
    """A turn that saves a work without a match."""
    return saving(**{"notes": "Niets gevonden.", **TITLE_GIVEN, **given})


def run(
    client: TestClient, scripts: list[Script], path: str, *turns: Turn
) -> tuple[Script, str]:
    """Curate a work with these turns, and return the script and how it ended."""
    script = Script(list(turns))
    scripts.append(script)
    work = artwork_id(client, path.rpartition("/")[2])
    return script, curated(client, work)["result"]


def titles(client: TestClient, path: str) -> dict[str, tuple[str, str]]:
    """Return the titles of a work by language, each with who gave it: a source by its
    name, or the Curator with whether it kept or translated it."""
    found = {}
    for language, one in stored_texts(client, "title", path).items():
        by = one.origin.name or one.origin.type
        if one.origin.type == "curator":
            by = f"{'kept' if one.kept else 'translated'} from {one.made_from}"
        found[language] = (one.text, by)
    return found


def lacks_title(client: TestClient, path: str) -> bool:
    missing: bool = detail(client, path)["texts"]["title"]["missing"]
    return missing


# A farm that a museum of the user calls so in either language, by the painter of FARM.
DUTCH, ENGLISH = "Boerderij in de sneeuw", "Farm in the Snow"
SIGNAC = "Paul Signac"
IN_ENGLISH = {"title": ENGLISH, "title_language": "nl", "artist_name": SIGNAC}
SOURCE = "My museum"


def has(museum: Museum, title: str, artist: str = SIGNAC) -> None:
    """Have the museum of the user find this work, whatever it is asked."""
    museum.answers["/mine"] = {"data": [a_work(title, artist)]}


def is_refused(script: Script) -> bool:
    """Tell whether a match was refused for its title."""
    reasons = (OTHER_TITLE, LONGER_TITLE)
    problems = (str(answer.get("problem", "")) for answer in script.answers)
    return any(reason in problem for problem in problems for reason in reasons)


def translate(client: TestClient, scripts: list[Script], path: str = FARM) -> None:
    """Have the Curator translate the title of a work, which nothing else has."""
    run(client, scripts, path, no_match(**IN_ENGLISH))
    assert titles(client, path)["en"] == (ENGLISH, "translated from nl")


def try_to_match(client: TestClient, scripts: list[Script], path: str = FARM) -> Script:
    """Have the Curator say that the farm of the museum is this work."""
    script, _ = run(client, scripts, path, matching(SOURCE), no_match())
    return script
