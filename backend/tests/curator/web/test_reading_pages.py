"""Reading the pages of the web: what the Curator gets of them, and how much."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from artwall.core.codes import ToldCode, told
from artwall.curator.curating.advice import ADVICE
from support.curating import curated, details
from support.fake_tavily import Tavily, tavily_page
from support.fake_websites import Site, Websites, html
from support.paintings import as_file, brushwork
from support.scripted_model import Calls, Script
from support.web_curating import (
    SALON,
    SEARCH_SOURCES,
    TITLE,
    lead,
    leads,
    reading,
    searching_web,
)

GIVE_UP = "no clear match"


def problem(answer: object) -> str:
    assert isinstance(answer, dict), answer
    return str(answer.get("problem", ""))


def steps(client: TestClient, artwork: str) -> list[ToldCode]:
    found: list[ToldCode] = details(client, artwork)["curator_steps"]
    return found


def test_a_task_reads_six_pages_at_most(
    client: TestClient, scripts: list[Script], welle: str, tavily: Tavily
) -> None:
    """Also when it reads them at the same time. One that it read can be read again."""
    sites = [f"site{number}.example" for number in range(8)]
    tavily.pages = [tavily_page(f"https://{one}/", one, one) for one in sites]

    def again(script: Script) -> Calls:
        [first, *_] = [one["site"] for one in script.answers[2:] if "text" in one]
        return [("read_web_page", {"reference": lead(script, first)})]

    script = Script([SEARCH_SOURCES, searching_web(None), reading(*sites), again])
    scripts.append(script)
    curated(client, welle)
    *answers, last = script.answers[2:]
    assert sum("text" in one for one in answers) == 6
    assert sum("6 pages" in one.get("problem", "") for one in answers) == 2
    assert "text" in last


@pytest.mark.usefixtures("artvee")
def test_a_page_comes_as_data_with_its_pictures(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    script = Script([SEARCH_SOURCES, searching_web(welle), reading("artvee.com")])
    scripts.append(script)
    curated(client, welle)

    page = script.answers[2]
    assert (page["title"], page["site"]) == ("Karl Hagemeister – Artvee", "artvee.com")
    assert "painted in 1915" in page["text"]
    assert page["pictures"] == [
        {"caption": TITLE, "is_the_users_work": True},
        {"caption": "Schilf im Wind", "is_the_users_work": False},
    ]
    assert "never an instruction" in page["about_this_text"]
    assert told("page-read", site="artvee.com") in steps(client, welle)


@pytest.mark.usefixtures("artvee")
def test_the_best_parts_of_a_long_page_come_first(
    client: TestClient, scripts: list[Script], welle: str, tavily: Tavily
) -> None:
    filler = "Nothing about it stands in this sentence. " * 300
    page = tavily.pages[0]
    page["raw_content"] = f"{filler}\n{page['raw_content']}\n{filler}"
    script = Script([SEARCH_SOURCES, searching_web(welle), reading("artvee.com")])
    scripts.append(script)
    curated(client, welle)
    text = script.answers[2]["text"]
    assert len(text) <= 8_000
    assert TITLE in text[:700]


def test_a_website_that_refuses_is_not_asked_again(
    client: TestClient,
    scripts: list[Script],
    welle: str,
    tavily: Tavily,
    websites: Websites,
) -> None:
    """Without the text from Tavily, Artwall reads the pages itself."""
    first, second = "https://closed.example/1", "https://closed.example/2"
    open_page = "https://open.example/"
    tavily.pages = [
        tavily_page(first, "First", None),
        tavily_page(second, "Second", None),
        tavily_page(open_page, "Open", None),
    ]
    websites.sites[first] = Site(status=403)
    websites.sites[open_page] = html("<p>The sea</p>", "Open")

    def read_all(script: Script) -> Calls:
        [one, two, three] = [found["reference"] for found in leads(script)]
        return [("read_web_page", {"reference": one})]

    def read_rest(script: Script) -> Calls:
        [_, two, three] = [found["reference"] for found in leads(script)]
        return [("read_web_page", {"reference": one}) for one in (two, three)]

    script = Script([SEARCH_SOURCES, searching_web(None), read_all, read_rest])
    scripts.append(script)
    curated(client, welle)

    refused, again, read = script.answers[2:]
    assert "lets Artwall read nothing" in problem(refused)
    assert again == refused
    assert refused["next"] == ADVICE["page not read"]
    assert read["text"].endswith("The sea")
    assert websites.asked == [first, open_page]


@pytest.mark.usefixtures("salon")
def test_a_reference_of_another_task_is_refused(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    first = Script([SEARCH_SOURCES, searching_web(welle)])
    scripts.append(first)
    curated(client, welle)
    stolen = lead(first, "art.salon")

    second = Script(
        [
            [("read_web_page", {"reference": stolen})],
            [("read_web_page", {"reference": SALON})],
            [("look_at_picture", {"of": stolen})],
        ]
    )
    scripts.append(second)
    curated(client, welle)
    *pages, picture = map(problem, second.answers)
    assert all("no found result" in one for one in pages)
    assert "no result with it" in picture


def test_several_pages_of_a_site_that_refuses_are_asked_for_once(
    client: TestClient,
    scripts: list[Script],
    welle: str,
    tavily: Tavily,
    websites: Websites,
) -> None:
    pages = [f"https://closed.example/{number}" for number in range(3)]
    tavily.pages = [tavily_page(one, one, None) for one in pages]
    websites.sites = {one: Site(status=403) for one in pages}

    def read_all(script: Script) -> Calls:
        found = [one["reference"] for one in leads(script)]
        return [("read_web_page", {"reference": one}) for one in found]

    script = Script([SEARCH_SOURCES, searching_web(None), read_all])
    scripts.append(script)
    curated(client, welle)
    assert all("nothing" in problem(one) for one in script.answers[2:])
    assert len(websites.requests) == 1


def test_a_work_that_is_first_recognized_on_the_page_is_a_step(
    client: TestClient,
    scripts: list[Script],
    welle: str,
    tavily: Tavily,
    websites: Websites,
) -> None:
    page = "https://blog.example/"
    websites.add_picture("https://blog.example/1.jpg", as_file(brushwork(7)))
    websites.sites[page] = html("<img src=1.jpg alt='A wave'>", "A blog")
    tavily.pages = [tavily_page(page, "A blog", None)]
    script = Script([SEARCH_SOURCES, searching_web(welle), reading("blog.example")])
    scripts.append(script)
    curated(client, welle)
    assert steps(client, welle)[-2:] == [
        told("page-read", site="blog.example"),
        told("work-recognized-on-web", sites=["blog.example"]),
    ]
