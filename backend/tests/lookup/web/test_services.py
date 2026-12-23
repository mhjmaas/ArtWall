"""What Tavily and a SearXNG answer, as the Curator gets it."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from artwall.lookup.web.exceptions import (
    NotJsonError,
    NotNowError,
)
from artwall.lookup.web.found import WebPicture
from artwall.lookup.web.search import WebSearch
from support.fake_searxng import SearXNG, general, image
from support.fake_tavily import Tavily, tavily_page
from support.web_requests import connect
from support.web_searching import search, used

ARTVEE = "https://artvee.com/dl/die-welle/"
PICTURE = "https://mdl.artvee.com/die-welle.jpg"


def test_tavily_gives_pages_with_their_text_and_pictures(
    client: TestClient, web: WebSearch, tavily: Tavily
) -> None:
    connect(client)
    tavily.pages = [
        tavily_page(
            ARTVEE,
            "Die Welle &amp; more\u200b",
            "Karl Hagemeister, Die Welle, 1915.\n<b>Oil</b>",
            (PICTURE, "Die Welle"),
            ("https://artvee.com/x.jpg", "A stormy sea with waves"),
            ("data:image/png;base64,AAAA", "None"),
        ),
        {"url": "javascript:alert(1)", "title": "Bad"},
        "not a page",  # type: ignore[list-item]
    ]
    tavily.images = [{"url": "https://i.example/1.jpg", "title": "Die Welle"}]

    found = search(client, web, "Hagemeister Die Welle")

    [page] = found.pages
    assert (page.address, page.title) == (ARTVEE, "Die Welle & more")
    assert page.text == "Karl Hagemeister, Die Welle, 1915.\nOil"
    # Only a caption whose words are on the page can prove anything.
    assert page.pictures == (
        WebPicture(PICTURE, "Die Welle", on_page=True),
        WebPicture("https://artvee.com/x.jpg", "A stormy sea with waves"),
    )
    assert found.pictures == (WebPicture("https://i.example/1.jpg", "Die Welle"),)
    assert tavily.searches == [
        {
            "query": "Hagemeister Die Welle",
            "search_depth": "basic",
            "max_results": 10,
            "include_images": True,
            "include_image_descriptions": True,
            "include_raw_content": "text",
        }
    ]


def test_searxng_gives_pictures_with_the_pages_that_they_are_on(
    client: TestClient, web: WebSearch, searxng: SearXNG
) -> None:
    connect(client, searxng.base, "searxng")
    searxng.asked.clear()
    searxng.general = [
        general("https://art.salon/1", "Hagemeister", "A painter"),
        general(ARTVEE, "Die Welle", "Oil on canvas"),
    ]
    searxng.images = [
        image(PICTURE, "Die Welle", ARTVEE),
        image("https://i.example/2.jpg", "Without a page", ""),
    ]

    found = search(client, web, "Die Welle")

    assert [page.address for page in found.pages] == ["https://art.salon/1", ARTVEE]
    artvee = found.pages[1]
    assert (artvee.snippet, artvee.text) == ("Oil on canvas", None)
    assert artvee.pictures == (WebPicture(PICTURE, "Die Welle"),)
    assert found.pictures == (WebPicture("https://i.example/2.jpg", "Without a page"),)
    assert [one["categories"] for one in searxng.asked] == ["images", "general"]
    assert used(client) == 1


def test_a_busy_service_is_waited_for_a_moment_but_not_long(
    client: TestClient, web: WebSearch, tavily: Tavily
) -> None:
    connect(client)
    tavily.status, tavily.retry_after = 429, 600
    with pytest.raises(NotNowError, match="busy"):
        search(client, web, "Die Welle")
    with pytest.raises(NotNowError, match="busy"):
        search(client, web, "La Rochelle")
    assert len(tavily.searches) == 1
    # The second one was never sent.
    assert used(client) == 1


def test_a_searxng_without_json_is_no_answer(
    client: TestClient, web: WebSearch, searxng: SearXNG
) -> None:
    connect(client, searxng.base, "searxng")
    searxng.gives_json = False
    with pytest.raises(NotJsonError):
        search(client, web, "Die Welle")


def test_an_empty_answer_of_silent_search_engines_is_not_kept(
    client: TestClient, web: WebSearch, searxng: SearXNG
) -> None:
    connect(client, searxng.base, "searxng")
    searxng.unresponsive = [["google", "Suspended: too many requests"]]
    with pytest.raises(NotNowError):
        search(client, web, "Die Welle")
    searxng.unresponsive = []
    searxng.general = [general(ARTVEE, "Die Welle")]
    assert search(client, web, "Die Welle").pages
