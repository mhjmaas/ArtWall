"""A work of WikiArt is described by its own text. For a work that another source found,
WikiArt is asked for nothing."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.core.codes import told
from support.curating import (
    BARE_LA_ROCHELLE,
    curated,
    details,
    found,
    looking_at,
    saving,
    searching,
)
from support.fake_source import Museum
from support.fake_wikiart import DETAILS, SEARCH, WikiArt, painting
from support.scripted_model import Calls, Script, Turn
from support.wikiart_requests import allow

REWRITTEN = "The old harbour of La Rochelle. Signac painted it in dots of colour."
TOLD = "Signac shows the old harbour of La Rochelle in small dots of colour."
IN_WIKIART: Turn = [("search_sources", {"where": "wikiart", "words": "La Rochelle"})]


def reading(number: int = 0) -> Turn:
    """A turn that looks for a description of a result that was found."""

    def calls(script: Script) -> Calls:
        return [("find_description", {"reference": found(script, number)})]

    return calls


@pytest.fixture(autouse=True)
def in_wikiart(client: TestClient, wikiart: WikiArt) -> None:
    """WikiArt has the work, with a description."""
    wikiart.paintings = [
        painting(11, "La Rochelle", "Paul Signac", 1921, description=TOLD)
    ]


def test_a_match_of_wikiart_is_described_by_its_own_text_also_a_short_one(
    client: TestClient, scripts: list[Script], signac: str, wikiart: WikiArt
) -> None:
    save = saving(
        verdict="the same work", result=0, description=REWRITTEN, description_from=0
    )
    script = Script(
        [searching("Signac"), IN_WIKIART, reading(), looking_at(signac), save]
    )
    scripts.append(script)

    assert curated(client, signac)["result"] == "curated"

    [text] = script.answers[2]["texts"]
    assert (text["reference"], text["text"]) == (found(script), TOLD)
    work = details(client, signac)
    assert work["description"] == REWRITTEN
    assert work["origins"]["description"] == {
        "type": "curator",
        "name": "WikiArt",
        "link": f"{wikiart.base}/en/paul-signac/la-rochelle-1921",
    }
    assert (
        told("read-about", title="La Rochelle", source="WikiArt")
        in work["curator_steps"]
    )
    # Only for the search that found it.
    assert len(wikiart.asked_for(SEARCH)) == len(wikiart.asked_for(DETAILS)) == 1


@pytest.mark.parametrize("own", [None, "A harbour."], ids=["no text", "a short one"])
def test_a_work_found_elsewhere_sends_wikiart_no_request(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    museum: Museum,
    wikiart: WikiArt,
    own: str | None,
) -> None:
    """Also when nothing else tells much about it."""
    work: dict[str, Any] = {**BARE_LA_ROCHELLE, "short_description": own}
    museum.answers["/search"] = {"data": [work]}
    script = Script(
        [
            searching("Signac"),
            reading(),
            looking_at(signac),
            saving(verdict="the same work", result=0),
        ]
    )
    scripts.append(script)

    assert curated(client, signac)["result"] == "curated"

    assert [one["text"] for one in script.answers[1]["texts"]] == ([own] if own else [])
    # That was for the keys.
    assert wikiart.asked == ["login"]


def test_a_text_that_the_spent_hour_keeps_back_makes_no_work_wait(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    museum: Museum,
    wikiart: WikiArt,
) -> None:
    """WikiArt has the text only with the details, for which there is no room left."""
    allow(client, 2)  # Checking the keys took one, and the search takes the other.
    museum.answers["/search"] = {"data": [BARE_LA_ROCHELLE]}
    script = Script(
        [
            searching("Signac"),
            IN_WIKIART,
            reading(1),
            looking_at(signac),
            saving(verdict="the same work", result=0),
        ]
    )
    scripts.append(script)

    assert curated(client, signac)["result"] == "curated"

    assert script.answers[1]["sources"][0]["source"] == "WikiArt"
    assert script.answers[2]["texts"] == []
    assert "leave the description out" in script.answers[2]["next"]
    assert wikiart.asked_for(DETAILS) == []
    assert details(client, signac)["origins"]["title"]["name"] == "Museum 1"
