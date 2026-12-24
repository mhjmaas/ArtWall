"""The web while the hour of WikiArt is spent, which comes before it otherwise."""

from __future__ import annotations

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from artwall.core.config import Settings
from support.curating import curated, details, saving
from support.fake_wikiart import WikiArt
from support.scripted_model import Script, Turn
from support.web_curating import (
    ARTIST,
    SEARCH_SOURCES,
    TITLE,
    looking_at_lead,
    naming,
    reading,
    saving_named,
    searching_web,
)
from support.wikiart_requests import give_keys

IN_WIKIART: Turn = [("search_sources", {"where": "wikiart", "words": "Die Welle"})]
FOUND = (TITLE, "artvee.com", f"{ARTIST}, {TITLE}")


@pytest.fixture
def settings(settings: Settings, wikiart: WikiArt) -> Settings:
    return replace(settings, wikiart_address=wikiart.base)


@pytest.mark.parametrize("known", [True, False], ids=["known before", "found out"])
@pytest.mark.usefixtures("artvee")
def test_a_work_that_the_web_has_does_not_wait_for_wikiart(
    client: TestClient,
    scripts: list[Script],
    welle: str,
    wikiart: WikiArt,
    known: bool,
) -> None:
    give_keys(client)
    wikiart.limit_reached = True
    if known:
        client.post("/api/sources/wikiart/search", json={"words": "Die Welle"})
    find: list[Turn] = [
        searching_web(welle),
        reading("artvee.com"),
        looking_at_lead(welle, "artvee.com"),
        naming("artvee.com", title=FOUND),
        saving_named(),
    ]
    first = [SEARCH_SOURCES] if known else [SEARCH_SOURCES, IN_WIKIART]
    script = Script([*first, *find])
    scripts.append(script)

    assert curated(client, welle)["result"] == "curated"

    assert details(client, welle)["title"] == TITLE
    assert ("WikiArt" in str(script.requests)) is not known


def test_the_web_is_searched_before_a_work_waits(
    client: TestClient, scripts: list[Script], welle: str, wikiart: WikiArt
) -> None:
    give_keys(client)
    wikiart.limit_reached = True
    client.post("/api/sources/wikiart/search", json={"words": "Die Welle"})
    script = Script([SEARCH_SOURCES, saving(), searching_web(welle), saving()])
    scripts.append(script)

    assert curated(client, welle)["result"] == "waits"

    assert "did not search the web yet" in script.answers[1]["problem"]
    assert len(script.requests) == 4
