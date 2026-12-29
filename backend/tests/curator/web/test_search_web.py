"""Searching the web: what the Curator gets, when it may, and how much."""

from __future__ import annotations

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from artwall.core.codes import ToldCode, told
from support.curating import curated, details, saving
from support.evidence import tell_nothing
from support.fake_source import Museum
from support.fake_tavily import Tavily, tavily_page
from support.fake_websites import Websites
from support.paintings import as_file, brushwork
from support.scripted_model import Calls, Script
from support.web_curating import (
    ARTVEE_PICTURE,
    SEARCH_SOURCES,
    TITLE,
    looking_at_lead,
    reading,
    searching_web,
)
from support.web_requests import WEB, limit, web_search

GIVE_UP = "no clear match"


def problem(answer: object) -> str:
    assert isinstance(answer, dict), answer
    return str(answer.get("problem", ""))


def steps(client: TestClient, artwork: str) -> list[ToldCode]:
    found: list[ToldCode] = details(client, artwork)["curator_steps"]
    return found


@pytest.mark.usefixtures("artvee", "salon")
def test_leads_tell_which_pages_show_the_work(
    client: TestClient, scripts: list[Script], welle: str, tavily: Tavily
) -> None:
    tavily.pages.insert(
        0, tavily_page("https://blog.example/1", "A blog", "Hagemeister painted.")
    )
    script = Script(
        [SEARCH_SOURCES, searching_web(welle), looking_at_lead(welle, "art.salon")]
    )
    scripts.append(script)
    curated(client, welle)

    answer = script.answers[1]
    assert answer["searches_left"] == 2
    assert [one["site"] for one in answer["leads"]] == [
        "artvee.com",
        "art.salon",
        "blog.example",
    ]
    first, _, last = answer["leads"]
    assert (first["same_picture"], first["can_read"]) == (True, True)
    assert first["title"] == "Karl Hagemeister – Artvee"
    assert (last["has_picture"], "closeness" in last) == (False, False)
    assert script.answers[3] == {"picture": "The Restless Sea", "source": "art.salon"}
    taken = steps(client, welle)
    searched = taken.index(told("web-searched", words="Hagemeister Die Welle"))
    assert taken[searched : searched + 2] == [
        told("web-searched", words="Hagemeister Die Welle"),
        told("work-recognized-on-web", sites=["artvee.com", "art.salon"]),
    ]


def test_a_recognized_picture_without_a_page_asks_to_find_that(
    client: TestClient,
    scripts: list[Script],
    welle: str,
    tavily: Tavily,
    websites: Websites,
) -> None:
    websites.add_picture(ARTVEE_PICTURE, as_file(brushwork(7)))
    tavily.images = [{"url": ARTVEE_PICTURE, "title": TITLE, "description": None}]
    script = Script([SEARCH_SOURCES, searching_web(welle), reading("mdl.artvee.com")])
    scripts.append(script)
    curated(client, welle)

    [found] = script.answers[1]["leads"]
    assert (found["can_read"], found["same_picture"]) == (False, True)
    assert "Search again" in script.answers[1]["next"]
    assert "without a page" in problem(script.answers[2])
    assert told("work-recognized-on-web", sites=["mdl.artvee.com"]) in (
        steps(client, welle)
    )


def test_pictures_of_the_website_itself_are_left_out(
    client: TestClient,
    scripts: list[Script],
    welle: str,
    tavily: Tavily,
    websites: Websites,
) -> None:
    own = [f"https://shop.example/{name}" for name in ("logo.png", "a.svg", "b.gif")]
    many = [f"https://shop.example/{number}.jpg" for number in range(9)]
    tavily.pages = [
        tavily_page(
            "https://shop.example/",
            "A shop",
            "Text",
            *((one, "") for one in (*own, *many)),
            ("https://shop.example/hagemeister_welle.jpg", ""),
        )
    ]
    scripts.append(Script([SEARCH_SOURCES, searching_web(welle)]))
    curated(client, welle)
    asked = websites.asked
    # After three without a picture, the site is taken to refuse them.
    assert asked[0] == "https://shop.example/hagemeister_welle.jpg"
    assert len(asked) == 3
    assert not set(asked) & set(own)


def test_the_web_comes_after_the_sources(
    client: TestClient, scripts: list[Script], welle: str, tavily: Tavily
) -> None:
    tell_nothing(client, welle)
    script = Script([searching_web(welle), SEARCH_SOURCES, searching_web(welle)])
    scripts.append(script)
    curated(client, welle)
    assert "Use search_sources first." == problem(script.answers[0])
    assert "leads" in script.answers[2]
    assert len(tavily.searches) == 1
    assert told("web-too-early") in (steps(client, welle))


def test_without_any_source_it_can_be_searched_right_away(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    for source in client.get("/api/sources").json()["sources"]:
        client.put(f"/api/sources/{source['id']}/enabled", json={"enabled": False})
    script = Script([searching_web(welle)])
    scripts.append(script)
    curated(client, welle)
    assert script.answers[0]["leads"] == []


def test_the_limit_for_a_work_holds_for_a_program_too(
    client: TestClient, scripts: list[Script], welle: str, tavily: Tavily
) -> None:
    limit(client, per_work=2)

    def many(script: Script) -> Calls:
        return [("search_web", {"words": f"Work {number}"}) for number in range(5)]

    def again(script: Script) -> Calls:
        return [("search_web", {"words": tavily.words[0]})]

    script = Script([SEARCH_SOURCES, many, again])
    scripts.append(script)
    curated(client, welle)

    answers = script.answers[1:]
    assert sum("used up" in problem(one) for one in answers) == 3
    # One that Artwall still has costs nothing.
    assert "leads" in answers[-1]
    assert answers[-1]["searches_left"] == 0
    assert len(tavily.searches) == 2
    assert web_search(client)["used_this_month"] == 2


def test_switching_it_off_counts_for_a_task_that_runs(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    def switched_off(script: Script) -> Calls:
        client.app.state.curator.library.web.settings.switch(False)  # type: ignore[attr-defined]
        return [("search_web", {"words": "Welle"})]

    script = Script([SEARCH_SOURCES, switched_off, saving()])
    scripts.append(script)
    curated(client, welle)
    assert problem(script.answers[1]) == "Web search was switched off."
    assert "saved" in script.answers[2]


def test_several_tasks_share_the_searches_of_the_month(
    client: TestClient, scripts: list[Script], welle: str, tavily: Tavily
) -> None:
    limit(client, per_month=1)
    first = Script([SEARCH_SOURCES, searching_web(None, "One")])
    scripts.append(first)
    curated(client, welle)
    client.app.state.curator.library.web.state()  # type: ignore[attr-defined]
    second = Script([SEARCH_SOURCES])
    scripts.append(second)
    curated(client, welle)
    assert "search_web" in first.offered[0]
    assert "search_web" not in second.offered[0]
    assert len(tavily.searches) == 1


def test_it_waits_for_wikiart_first(
    client: TestClient, scripts: list[Script], welle: str, museum: Museum
) -> None:
    store = client.app.state.curator.library.sources  # type: ignore[attr-defined]
    store.change("wikiart", lambda one: replace(one, enabled=True))
    script = Script([SEARCH_SOURCES, searching_web(welle)])
    scripts.append(script)
    curated(client, welle)
    assert "“wikiart” as where" in problem(script.answers[1])
    assert client.get(WEB).json()["used_this_month"] == 0
