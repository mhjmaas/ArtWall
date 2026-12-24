"""Once Artwall recognized a work, it reads what there is to describe it by before the
Curator is asked: in Wikipedia, and else in WikiArt."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.choices import EVERYTHING, Choices, chosen
from artwall.core.config import Settings
from artwall.curator.curating.advice import ADVICE
from artwall.curator.tools import describing
from artwall.lookup.client import SourceRefusesError
from support.by_artist import ARTIST, RIGHT, RIGHT_TITLE, give_sisleys
from support.curating import CHOSEN, curated, details, edit, saving
from support.evidence import evidence_of
from support.fake_wikiart import LOGIN, SEARCH, WikiArt, painting
from support.fake_wikidata import Wikidata, in_wikipedia, open_wikidata, wikipedia_at
from support.scripted_model import Calls, Script
from support.wikiart_requests import give_keys

ITEM = f"Q{9_000 + RIGHT}"
TITLE = "Snow at Louveciennes (Sisley)"
ARTICLE = "Snow at Louveciennes is a painting by Alfred Sisley of a quiet road. " * 5
REWRITTEN = "A quiet road lies under snow. Sisley painted it at Louveciennes."
TOLD = "Sisley shows a quiet road at Louveciennes under fresh snow."


@pytest.fixture
def wikidata() -> Iterator[Wikidata]:
    """Wikidata with an article about the work that the file holds."""
    with open_wikidata() as found:
        give_sisleys(found)
        found.items[ITEM] = in_wikipedia(found.items[ITEM], en=TITLE)
        found.articles["en"] = {TITLE: (ITEM, ARTICLE)}
        yield found


@pytest.fixture
def settings(settings: Settings, wikidata: Wikidata) -> Settings:
    return replace(settings, wikipedia_address=wikipedia_at(wikidata.base))


@pytest.fixture(autouse=True)
def wikipedia_on(client: TestClient) -> None:
    client.put("/api/sources/wikipedia/enabled", json={"enabled": True})


@pytest.fixture
def no_article(wikidata: Wikidata) -> None:
    del wikidata.items[ITEM]["sitelinks"]


def described(script: Script) -> dict[str, Any]:
    """Return the text that the model got, with the result that it is about."""
    found: dict[str, Any] = evidence_of(script)["to_describe_it"]
    return found


def give_up(
    client: TestClient,
    scripts: list[Script],
    work: str,
    choices: Choices = EVERYTHING,
) -> dict[str, Any]:
    """Curate a work without a match, and return what Artwall found out."""
    script = Script([saving(), saving()])
    scripts.append(script)
    curated(client, work, choices)
    evidence = evidence_of(script)
    # Whatever there is to do about a description, saving is said once, at the end.
    before, saving_comes_last, after = evidence["next"].partition(ADVICE["then save"])
    assert (saving_comes_last, after) == (ADVICE["then save"], "")
    assert "save it now" not in before
    return evidence


def test_the_article_is_there_to_describe_the_match_by_at_once(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    def save(script: Script) -> Calls:
        text = described(script)
        given = {
            "verdict": "the same work",
            "notes": "Found it.",
            "result": text["about_result"],
            "description": REWRITTEN,
            "description_from": text["texts"][0]["reference"],
        }
        return [("save_details", {**given, **CHOSEN})]

    script = Script([save])
    scripts.append(script)

    assert curated(client, winter)["result"] == "curated"

    text = described(script)
    [found] = evidence_of(script)["recognized"]
    assert text["about_result"] == found["reference"]
    assert text["texts"][0]["title"] == TITLE
    assert ADVICE["described"] in evidence_of(script)["next"]
    assert "next" not in text
    after = details(client, winter)
    assert after["description"] == REWRITTEN
    assert after["origins"]["description"]["name"] == "Wikipedia"
    assert f"Read about “{RIGHT_TITLE}” in Wikipedia" in after["curator_steps"]


@pytest.mark.usefixtures("no_article")
def test_without_an_article_wikiart_is_asked(
    client: TestClient, scripts: list[Script], winter: str, wikiart: WikiArt
) -> None:
    give_keys(client)
    wikiart.paintings = [painting(1, RIGHT_TITLE, ARTIST, 1878, description=TOLD)]

    text = give_up(client, scripts, winter)["to_describe_it"]

    [work] = text["texts"]
    assert (work["source"], work["text"]) == ("WikiArt", TOLD)
    steps = details(client, winter)["curator_steps"]
    nothing = steps.index(f"Found nothing more about “{RIGHT_TITLE}” in Wikipedia")
    assert steps[nothing + 1] == (
        f"Looked for a description of “{RIGHT_TITLE}” in WikiArt"
    )


def test_wikiart_is_not_asked_when_an_article_tells_enough(
    client: TestClient, scripts: list[Script], winter: str, wikiart: WikiArt
) -> None:
    give_keys(client)

    give_up(client, scripts, winter)

    assert wikiart.asked_for(SEARCH) == []


@pytest.mark.usefixtures("no_article")
def test_with_nothing_to_find_it_hears_to_leave_the_description_out(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    evidence = give_up(client, scripts, winter)

    assert evidence["to_describe_it"]["texts"] == []
    assert ADVICE["not described"] in evidence["next"]


@pytest.mark.usefixtures("no_article")
def test_wikiarts_spent_hour_is_told_and_the_work_does_not_wait(
    client: TestClient, scripts: list[Script], winter: str, wikiart: WikiArt
) -> None:
    give_keys(client)
    limits = {"per_minute": 6_000, "per_hour": 1}  # Only for the keys.
    assert client.put("/api/sources/wikiart", json=limits).status_code == 200
    script = Script([saving(), saving()])
    scripts.append(script)

    assert curated(client, winter)["result"] == "unable-to-match"

    [problem] = described(script)["problems"]
    assert "WikiArt was asked as often as it allows in an hour" in problem
    # Asking again within the task tells no more.
    assert ADVICE["not described"] in evidence_of(script)["next"]
    assert wikiart.asked_for(SEARCH) == []


@pytest.mark.usefixtures("no_article")
def test_a_place_that_fails_is_only_told_and_can_be_asked_once_more(
    client: TestClient, scripts: list[Script], winter: str, wikiart: WikiArt
) -> None:
    """Nothing says yet that nothing describes the work."""
    give_keys(client)
    wikiart.paintings = [painting(1, RIGHT_TITLE, ARTIST, 1878, description=TOLD)]
    wikiart.broken = {SEARCH, LOGIN}

    def ask_again(script: Script) -> Calls:
        wikiart.broken.clear()
        reference = described(script)["about_result"]
        return [("find_description", {"reference": reference})]

    script = Script([ask_again, saving(), saving()])
    scripts.append(script)
    curated(client, winter)

    text = described(script)
    [problem] = text["problems"]
    assert problem.startswith("Could not look for a description in WikiArt: ")
    assert text["texts"] == []
    what_next = evidence_of(script)["next"]
    assert ADVICE["not described yet"] in what_next
    assert "find_description" in what_next
    assert evidence_of(script)["recognized"][0]["title"] == RIGHT_TITLE
    assert [one["text"] for one in script.answers[0]["texts"]] == [TOLD]


def test_a_description_that_stays_needs_no_text(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    edit(client, winter, {"description": "The view from our house."})

    assert "to_describe_it" not in give_up(client, scripts, winter)


def test_when_only_the_missing_is_filled_in_a_description_needs_none(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    only_missing = chosen(["details"], again=False)

    assert "to_describe_it" in give_up(client, scripts, winter, only_missing)
    edit(client, winter, {"description": "Mine."})
    assert "to_describe_it" not in give_up(client, scripts, winter, only_missing)


@pytest.mark.usefixtures("no_article")
def test_a_place_that_refuses_is_not_worth_asking_again(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def refuse(*_: object, **__: object) -> None:
        raise SourceRefusesError("search_address", "WikiArt lets Artwall have nothing.")

    give_keys(client)
    monkeypatch.setattr(describing, "search", refuse)

    evidence = give_up(client, scripts, winter)

    assert "lets Artwall have nothing" in str(evidence["to_describe_it"]["problems"])
    assert ADVICE["not described"] in evidence["next"]


@pytest.mark.usefixtures("no_article")
def test_a_text_that_may_be_about_another_work_is_looked_at_before_saving(
    client: TestClient, scripts: list[Script], winter: str, wikiart: WikiArt
) -> None:
    give_keys(client)
    wikiart.paintings = [painting(1, "Snow Road", ARTIST, 1879, description=TOLD)]
    wikiart.paintings[0]["title"] = f"{RIGHT_TITLE} Road"

    evidence = give_up(client, scripts, winter)

    assert ADVICE["perhaps described"] in evidence["next"]
