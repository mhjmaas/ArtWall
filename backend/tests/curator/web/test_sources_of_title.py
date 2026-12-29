"""After a work is named from the web, Artwall searches the sources for its title, and
says what they have, so that a museum's record can be saved instead of the page."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.curator.curating import sources_of_title
from artwall.curator.curating.web_naming import SAVE_FROM_SOURCE, SOURCES_NOT_SAME
from support.asking_again import then
from support.curating import CHOSEN, curated, details
from support.fake_source import NOTHING, Answer, ByWords, Museum, busy_for
from support.lookup_requests import add_museum
from support.paintings import as_file, brushwork
from support.scripted_model import Calls, Script
from support.web_curating import (
    ARTIST,
    SEARCH_SOURCES,
    TITLE,
    looking_at_lead,
    named,
    naming,
    reading,
    saving_named,
    searching_web,
)

SAME = 7
MATCH: dict[str, Any] = {
    "id": 1,
    "title": TITLE,
    "artist_title": ARTIST,
    "date_start": 1915,
    "image_id": "right",
}
FROM_ARTVEE = (TITLE, "artvee.com", f"{ARTIST}, {TITLE}")
MUSEUM_PICTURE = "/pictures/right.jpg"


def picture_of_the_work() -> bytes:
    return as_file(brushwork(SAME).resize((640, 480)))


def looking_at_the_source(artwork: str) -> Any:
    """A turn that looks at the user's picture and at the picture of the source."""

    def calls(script: Script) -> Calls:
        source = named(script)["sources_with_title"]["sources"][0]["results"][0]
        return [
            ("look_at_picture", {"of": artwork}),
            ("look_at_picture", {"of": source["reference"]}),
        ]

    return calls


def saving_the_source() -> Any:
    """A turn that saves the result of the sources that Artwall reported."""

    def calls(script: Script) -> Calls:
        found = named(script)["sources_with_title"]
        [source] = found["sources"]
        reference = source["results"][0]["reference"]
        given = {
            "verdict": "the same work",
            "result": reference,
            "notes": "Found in the museum.",
            **CHOSEN,
        }
        return [("save_details", given)]

    return calls


@pytest.mark.usefixtures("artvee")
def test_the_title_of_a_named_work_is_searched_in_the_sources(
    client: TestClient, scripts: list[Script], welle: str, museum: Museum
) -> None:
    museum.answers["/search"] = ByWords(
        {TITLE: Answer({"data": [MATCH]})}, Answer(NOTHING)
    )
    museum.answers[MUSEUM_PICTURE] = Answer(
        picture_of_the_work(), headers={"Content-Type": "image/jpeg"}
    )
    script = Script(
        [
            SEARCH_SOURCES,
            searching_web(welle),
            reading("artvee.com"),
            looking_at_lead(welle, "artvee.com"),
            naming("artvee.com", title=FROM_ARTVEE),
            looking_at_the_source(welle),
            saving_the_source(),
        ]
    )
    scripts.append(script)
    assert curated(client, welle)["result"] == "curated"

    answer = named(script)
    assert answer["next"] == SAVE_FROM_SOURCE
    found = details(client, welle)
    assert (found["title"], found["artist"], found["year"]) == (TITLE, ARTIST, 1915)


@pytest.mark.usefixtures("artvee")
def test_a_title_the_sources_do_not_have_is_reported_as_not_found(
    client: TestClient, scripts: list[Script], welle: str, museum: Museum
) -> None:
    museum.answers["/search"] = NOTHING
    script = Script(
        [
            SEARCH_SOURCES,
            searching_web(welle),
            reading("artvee.com"),
            naming("artvee.com", title=FROM_ARTVEE),
        ]
    )
    scripts.append(script)
    curated(client, welle)

    answer = named(script)
    assert answer["sources_with_title"]["sources"][0]["results"] == []
    assert answer["next"].startswith(SOURCES_NOT_SAME.strip())


@pytest.mark.usefixtures("artvee")
def test_the_same_title_is_searched_once_in_a_task(
    client: TestClient, scripts: list[Script], welle: str, museum: Museum
) -> None:
    museum.answers["/search"] = NOTHING
    script = Script(
        [
            SEARCH_SOURCES,
            searching_web(welle),
            reading("artvee.com"),
            naming("artvee.com", title=FROM_ARTVEE),
            naming("artvee.com", title=FROM_ARTVEE),
        ]
    )
    scripts.append(script)
    curated(client, welle)

    assert "sources_with_title" in script.answers[3]
    assert "sources_with_title" not in script.answers[4]


@pytest.mark.usefixtures("artvee")
def test_a_title_the_sources_were_already_asked_for_is_not_asked_again(
    client: TestClient, scripts: list[Script], welle: str, museum: Museum
) -> None:
    """Another spelling in case is the same name, so the museum is asked once."""
    museum.answers["/search"] = NOTHING
    script = Script(
        [
            [("search_sources", {"words": TITLE.lower()})],
            searching_web(welle),
            reading("artvee.com"),
            naming("artvee.com", title=FROM_ARTVEE),
        ]
    )
    scripts.append(script)
    curated(client, welle)

    assert "sources_with_title" not in named(script)
    asked = [
        request
        for request in museum.requests
        if request["query"].get("q") == [TITLE.lower()]
    ]
    assert len(asked) == 1


@pytest.mark.usefixtures("artvee")
def test_only_a_source_that_was_not_searched_for_the_title_is_asked(
    client: TestClient, scripts: list[Script], welle: str, museum: Museum
) -> None:
    """One that is new, or that did not answer while Artwall gathered."""
    museum.answers["/search"] = NOTHING

    another = add_museum(client, museum, name="Another museum", per_minute=6_000)
    client.put(f"/api/sources/{another}/enabled", json={"enabled": False})
    sources = client.app.state.curator.library.sources  # type: ignore[attr-defined]

    def switch_on() -> None:
        sources.change(another, lambda one: replace(one, enabled=True))

    script = Script(
        [
            [("search_sources", {"words": TITLE})],
            searching_web(welle),
            reading("artvee.com"),
            then(switch_on, naming("artvee.com", title=FROM_ARTVEE)),
        ]
    )
    scripts.append(script)
    curated(client, welle)

    found = named(script)["sources_with_title"]
    assert [one["source"] for one in found["sources"]] == ["Another museum"]


@pytest.mark.usefixtures("artvee")
def test_a_source_that_asks_to_wait_does_not_lose_the_match(
    client: TestClient,
    scripts: list[Script],
    welle: str,
    museum: Museum,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sources_of_title, "SECONDS_FOR_ANSWER", 0.3, raising=False)
    museum.answers["/search"] = ByWords({TITLE: busy_for(300)}, Answer(NOTHING))
    script = Script(
        [
            SEARCH_SOURCES,
            searching_web(welle),
            reading("artvee.com"),
            looking_at_lead(welle, "artvee.com"),
            naming("artvee.com", title=FROM_ARTVEE),
            saving_named(),
        ]
    )
    scripts.append(script)

    assert curated(client, welle)["result"] == "curated"

    [silent] = named(script)["sources_with_title"]["sources"]
    assert silent["problem"] == "Museum 1 took too long to answer."


@pytest.mark.usefixtures("artvee")
def test_the_curator_tells_which_language_the_title_on_a_page_is_in(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    script = Script(
        [
            SEARCH_SOURCES,
            searching_web(welle),
            reading("artvee.com"),
            looking_at_lead(welle, "artvee.com"),
            naming("artvee.com", title_language="German", title=FROM_ARTVEE),
            saving_named(title="Waves", title_language="de"),
        ]
    )
    scripts.append(script)
    assert curated(client, welle)["result"] == "curated"

    assert "name_missing" not in script.answers[-1]
    titles = details(client, welle)["texts"]["title"]
    assert titles["by_language"] == {"en": "Waves"}
    assert (titles["others"], titles["made_from"]) == (["de", "und"], "de")
