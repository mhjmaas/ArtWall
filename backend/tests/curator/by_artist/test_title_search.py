"""A search that recognizes nothing is followed by one for the title of the user's work
alone, because a source can have the work under another name than the artist's."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from artwall.curator.tools import title_search
from support.by_artist import RIGHT, SEARCHED_TITLE, looking_at_new, searching_like
from support.curating import curated, details, saving
from support.fake_source import Answer, InTurns, Museum
from support.fake_wikiart import SEARCH, WikiArt
from support.fake_wikidata import Wikidata
from support.lookup_requests import add_museum
from support.paintings import as_file, brushwork
from support.scripted_model import Script, Turn
from support.title_search import answers_to, hang
from support.wikiart_requests import give_keys


def searches(wikidata: Wikidata) -> list[str]:
    """Return the words of the searches, without the kinds of art."""
    return [
        one["query"]["srsearch"][0].partition(" haswbstatement")[0]
        for one in wikidata.requests
        if "srsearch" in one["query"]
    ]


def test_a_work_under_another_name_is_found_by_its_title_alone(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    hang(wikidata, 1, SEARCHED_TITLE, RIGHT)
    script = Script(
        [
            searching_like(winter, "Alfred Sisley Winter Landscape"),
            looking_at_new(winter),
            looking_at_new(winter, save=True),
        ]
    )
    scripts.append(script)

    assert curated(client, winter)["result"] == "curated"

    answer = script.answers[0]
    assert answer["sources"] == [{"source": "Wikidata", "results": []}]
    by_title = answer["title_search"]
    assert by_title["words"] == SEARCHED_TITLE
    assert "Artwall also searched" in by_title["why"]
    [source] = by_title["sources"]
    [result] = source["results"]
    assert source["source"] == "Wikidata"
    assert (result["title"], result["artist"]) == (SEARCHED_TITLE, "Robert Havell")
    assert result["same_picture"] is True
    after = details(client, winter)
    assert (after["title"], after["artist"]) == (SEARCHED_TITLE, "Robert Havell")
    assert f"Searched Wikidata for “{SEARCHED_TITLE}”" in after["curator_steps"]


def test_only_new_results_are_told_and_the_three_closest_of_each_source(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    hang(wikidata, 0, f"{SEARCHED_TITLE} at Marly", 30)
    for number in range(1, 5):
        hang(wikidata, number, f"{SEARCHED_TITLE} {number}", 30 + number)

    [answer] = answers_to(client, scripts, winter, f"{SEARCHED_TITLE} at Marly")

    [own] = answer["sources"]
    assert [one["title"] for one in own["results"]] == [f"{SEARCHED_TITLE} at Marly"]
    [new] = answer["title_search"]["sources"]
    assert len(new["results"]) == 3
    assert f"{SEARCHED_TITLE} at Marly" not in [one["title"] for one in new["results"]]
    closeness = [one["closeness"] for one in new["results"]]
    assert closeness == sorted(closeness, reverse=True)


def test_when_the_title_finds_nothing_new_it_hears_only_that(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    hang(wikidata, 1, f"{SEARCHED_TITLE} at Marly", 30)

    [answer] = answers_to(client, scripts, winter, f"{SEARCHED_TITLE} at Marly")

    assert answer["title_search"]["words"] == SEARCHED_TITLE
    assert answer["title_search"]["sources"] == []


def test_the_title_is_searched_once_for_a_work(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    first, second = answers_to(client, scripts, winter, "Sisley Winter", "Sisley Cold")

    assert "title_search" in first
    assert "title_search" not in second
    assert searches(wikidata) == ["Sisley Winter", SEARCHED_TITLE, "Sisley Cold"]


def test_two_searches_in_one_turn_search_the_title_once(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    both: Turn = [
        ("search_sources", {"words": words, "like": winter})
        for words in ("Sisley Winter", "Sisley Cold")
    ]
    scripts.append(Script([both, saving(winter)]))

    curated(client, winter)

    assert searches(wikidata).count(SEARCHED_TITLE) == 1


def test_near_the_end_of_the_task_the_title_is_not_searched(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(title_search, "SECONDS_TO_DECIDE", 10_000.0)

    [answer] = answers_to(client, scripts, winter, "Sisley Winter")

    assert "title_search" not in answer


def test_words_that_were_searched_already_are_not_searched_again(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    answers = answers_to(client, scripts, winter, "landscape, WINTER", "Sisley Winter")

    assert not any("title_search" in one for one in answers)
    assert searches(wikidata) == ["landscape, WINTER", "Sisley Winter"]


def test_a_search_that_recognizes_the_work_or_compares_nothing_is_enough(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    script = Script(
        [
            [("search_sources", {"words": "Sisley Winter"})],
            searching_like(winter, f"Snow {RIGHT}"),
            searching_like(winter, "Sisley Cold"),
            saving(winter),
        ]
    )
    scripts.append(script)

    curated(client, winter)

    assert not any("title_search" in one for one in script.answers)
    assert SEARCHED_TITLE not in searches(wikidata)


def test_wikiart_and_wikipedia_are_not_asked_for_the_title(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    wikidata: Wikidata,
    wikiart: WikiArt,
) -> None:
    give_keys(client)
    client.put("/api/sources/wikipedia/enabled", json={"enabled": True})

    [answer] = answers_to(client, scripts, winter, "Sisley Winter")

    assert answer["title_search"]["words"] == SEARCHED_TITLE
    assert wikiart.asked_for(SEARCH) == []
    assert not [one for one in wikidata.requests if "wikipedia" in one["path"]]


def test_a_source_that_refused_is_not_asked_for_the_title(
    client: TestClient, scripts: list[Script], winter: str, museum: Museum
) -> None:
    museum.answers["/search"] = Answer({}, 404)
    add_museum(client, museum)

    [answer] = answers_to(client, scripts, winter, "Sisley Winter")

    assert "problem" in answer["sources"][1]
    assert "title_search" in answer
    assert museum.paths == ["/search"]


@pytest.mark.parametrize("recognized", [False, True])
def test_an_answer_without_room_for_both_tells_what_matters_most(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    museum: Museum,
    recognized: bool,
) -> None:
    def long(first: int) -> Answer:
        works = [
            {
                "id": number,
                "title": f"{'Long ' * 24}{number}",
                "short_description": "a " * 750,
            }
            for number in range(first, first + 10)
        ]
        works[-1]["image_id"] = "right" if recognized and first else "none"
        return Answer({"data": works})

    museum.answers["/search"] = InTurns([long(0), long(10), long(20), long(30)])
    museum.answers["/pictures/right.jpg"] = Answer(as_file(brushwork(RIGHT)))
    for number in (1, 2):
        add_museum(client, museum, name=f"Museum {number}")

    [answer] = answers_to(client, scripts, winter, "Sisley Winter")

    if recognized:
        assert answer["sources"] == []
        assert "no room" in answer["left_out"]
        [found, _] = answer["title_search"]["sources"]
        assert [one["same_picture"] for one in found["results"]] == [True]
    else:
        assert [len(one["results"]) for one in answer["sources"]] == [0, 10, 10]
        assert "title_search" not in answer


def test_a_title_that_was_searched_without_comparing_is_searched_to_compare(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    hang(wikidata, 1, SEARCHED_TITLE, RIGHT)
    script = Script(
        [
            [("search_sources", {"words": SEARCHED_TITLE})],
            searching_like(winter, "Sisley Winter"),
            saving(winter),
        ]
    )
    scripts.append(script)

    curated(client, winter)

    first, second = script.answers[:2]
    assert "same_picture" not in first["sources"][0]["results"][0]
    [found] = second["title_search"]["sources"]
    assert found["results"][0]["same_picture"] is True
    # Wikidata's answer to the title was kept, so it was not asked twice.
    assert searches(wikidata) == [SEARCHED_TITLE, "Sisley Winter"]
