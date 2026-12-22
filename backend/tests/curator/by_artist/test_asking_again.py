"""A source that did not answer is asked again before the Curator gives a work up, and
the notes say so when it still does not."""

from __future__ import annotations

from fastapi.testclient import TestClient

from support.asking_again import DOWN, SNOW, looking_at_it, saving_it, then, told_again
from support.by_artist import ARTIST, RIGHT_TITLE, listing, searching_like
from support.curating import CHOSEN, curated, details, saving
from support.fake_source import NOTHING, Answer, InTurns, Museum
from support.fake_wikiart import SEARCH, WikiArt
from support.fake_wikidata import Wikidata
from support.giving_up import refused_for_the_picture
from support.lookup_requests import add_museum
from support.scripted_model import Calls, Script
from support.wikiart_requests import give_keys


def test_a_search_that_failed_is_tried_again_and_reaches_the_curator(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    museum_only.answers["/search"] = InTurns([DOWN, Answer({"data": [SNOW]})])
    script = Script(
        [
            searching_like(winter),
            saving(winter),
            looking_at_it(winter),
            saving_it(winter),
        ]
    )
    scripts.append(script)

    assert curated(client, winter)["result"] == "curated"

    assert "problem" in script.answers[0]["sources"][0]
    # The museum has the work, so the save is refused.
    assert refused_for_the_picture(script.answers[1])
    told = told_again(script)
    assert "did not answer before" in told["why"]
    [found] = told["found"]
    assert found["searched_for"] == "Winter Landscape"
    [result] = found["sources"][0]["results"]
    assert (result["title"], result["same_picture"]) == (RIGHT_TITLE, True)
    after = details(client, winter)
    assert after["title"] == RIGHT_TITLE
    assert "worth curating again" not in after["curators_notes"]
    assert museum_only.paths.count("/search") == 2


def test_an_artists_list_that_failed_is_tried_again(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    wikidata.broken = True

    def recover() -> None:
        wikidata.broken = False

    script = Script(
        [
            listing(like=winter),
            then(recover, saving(winter)),
            looking_at_it(winter),
            saving_it(winter),
        ]
    )
    scripts.append(script)

    assert curated(client, winter)["result"] == "curated"

    [found] = told_again(script)["found"]
    assert found["works_by"] == ARTIST
    assert found["works"][0]["same_picture"] is True
    assert details(client, winter)["title"] == RIGHT_TITLE


def test_after_a_match_nothing_is_asked_again_or_told(
    client: TestClient, scripts: list[Script], winter: str, museum: Museum
) -> None:
    museum.answers["/search"] = DOWN
    add_museum(client, museum)

    def saving_found(script: Script) -> Calls:
        found = script.answers[0]["sources"][0]["results"][0]["reference"]
        given = {"id": winter, "verdict": "the same work", "notes": "The same."}
        return [("save_details", {**given, "result": found, **CHOSEN})]

    def looking_at(script: Script) -> Calls:
        found = script.answers[0]["sources"][0]["results"][0]["reference"]
        return [
            ("look_at_picture", {"id": winter}),
            ("look_at_found_picture", {"reference": found}),
        ]

    scripts.append(
        Script([searching_like(winter, RIGHT_TITLE), looking_at, saving_found])
    )

    assert curated(client, winter)["result"] == "curated"

    assert museum.paths.count("/search") == 1
    assert "did not answer" not in details(client, winter)["curators_notes"]


def test_a_request_that_the_curator_repeated_itself_is_done(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    museum_only.answers["/search"] = InTurns([DOWN, Answer(NOTHING)])
    script = Script([searching_like(winter), searching_like(winter), saving(winter)])
    scripts.append(script)

    curated(client, winter)

    assert museum_only.paths.count("/search") == 2
    assert details(client, winter)["curators_notes"] == "Nothing clear."


def test_what_it_saved_stays_when_it_stops_after_hearing_more(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    other = {**SNOW, "image_id": "none"}
    museum_only.answers["/search"] = InTurns([DOWN, Answer({"data": [other]})])
    script = Script([searching_like(winter), saving(winter)])
    scripts.append(script)

    assert curated(client, winter)["result"] == "unable-to-match"

    assert told_again(script)
    assert details(client, winter)["curators_notes"] == "Nothing clear."


def test_the_title_is_searched_as_well_once_the_source_answers(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    museum_only.answers["/search"] = InTurns(
        [DOWN, Answer(NOTHING), Answer({"data": [SNOW]})]
    )
    script = Script([searching_like(winter, "Sisley cold"), saving(winter)])
    scripts.append(script)

    curated(client, winter)

    words = [
        one["query"]["q"][0] for one in museum_only.requests if "q" in one["query"]
    ]
    assert words == ["Sisley cold", "Sisley cold", "Winter Landscape"]
    [found] = told_again(script)["found"]
    assert found["searched_for"] == "Winter Landscape"


def test_once_the_work_is_recognized_the_rest_is_not_asked(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    museum_only.answers["/search"] = InTurns([DOWN, DOWN, Answer({"data": [SNOW]})])
    script = Script(
        [
            searching_like(winter, "Winter Landscape"),
            searching_like(winter, "Sisley snow"),
            saving(winter),
            looking_at_it(winter),
            saving_it(winter),
        ]
    )
    scripts.append(script)

    curated(client, winter)

    assert museum_only.paths.count("/search") == 3
    assert details(client, winter)["title"] == RIGHT_TITLE


def test_a_work_waits_when_wikiarts_hour_ends_while_asking_again(
    client: TestClient, scripts: list[Script], winter: str, wikiart: WikiArt
) -> None:
    give_keys(client)
    limits = {"per_minute": 6_000, "per_hour": 2}  # Keys, and a search.
    assert client.put("/api/sources/wikiart", json=limits).status_code == 200
    wikiart.broken = {SEARCH}
    scripts.append(
        Script(
            [
                [("search_sources", {"words": "Sisley"})],
                [("search_wikiart", {"words": "Sisley", "like": winter})],
                saving(winter),
            ]
        )
    )

    assert curated(client, winter)["result"] == "waits"

    assert len(wikiart.asked_for(SEARCH)) == 1
    assert details(client, winter)["curators_notes"] is None
