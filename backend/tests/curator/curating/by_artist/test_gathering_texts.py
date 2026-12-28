"""Once Artwall recognized a work, it reads what there is to describe it by before the
Curator is asked."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.saving.choices import EVERYTHING, Choices, chosen
from artwall.core.codes import told
from artwall.core.config import Settings
from artwall.curator.curating.advice import ADVICE
from artwall.curator.tools import describing
from artwall.lookup.exceptions import SourceRefusesError
from support.by_artist import ARTIST, RIGHT, RIGHT_TITLE, give_sisleys
from support.curating import CHOSEN, curated, details, edit, saving
from support.evidence import evidence_of
from support.fake_wikiart import WikiArt, painting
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
    assert (
        told("read-about", title=RIGHT_TITLE, source="Wikipedia")
        in after["curator_steps"]
    )


@pytest.mark.usefixtures("no_article")
def test_with_nothing_to_find_it_hears_to_leave_the_description_out(
    client: TestClient, scripts: list[Script], winter: str, wikiart: WikiArt
) -> None:
    """WikiArt is not asked for one, although it has the work."""
    give_keys(client)
    wikiart.paintings = [painting(1, RIGHT_TITLE, ARTIST, 1878, description=TOLD)]

    evidence = give_up(client, scripts, winter)

    assert evidence["to_describe_it"]["texts"] == []
    assert ADVICE["not described"] in evidence["next"]
    assert wikiart.asked == ["login"]  # For the keys.


def test_a_wikipedia_that_fails_is_only_told_and_can_be_asked_once_more(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    """Nothing says yet that nothing describes the work."""
    wikidata.wikipedia_broken = True

    def ask_again(script: Script) -> Calls:
        wikidata.wikipedia_broken = False
        reference = described(script)["about_result"]
        return [("find_description", {"reference": reference})]

    script = Script([ask_again, saving(), saving()])
    scripts.append(script)
    curated(client, winter)

    text = described(script)
    [problem] = text["problems"]
    assert problem.startswith("Could not read about this work in Wikipedia: ")
    assert text["texts"] == []
    what_next = evidence_of(script)["next"]
    assert ADVICE["not described yet"] in what_next
    assert "find_description" in what_next
    assert evidence_of(script)["recognized"][0]["title"] == RIGHT_TITLE
    assert [one["title"] for one in script.answers[0]["texts"]] == [TITLE]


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


def test_a_wikipedia_that_refuses_is_not_worth_asking_again(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def refuse(*_: object) -> None:
        raise SourceRefusesError(
            "address",
            told("source-refuses", source="Wikipedia"),
            "Wikipedia lets Artwall have nothing.",
        )

    monkeypatch.setattr(describing, "article_about", refuse)

    evidence = give_up(client, scripts, winter)

    assert "lets Artwall have nothing" in str(evidence["to_describe_it"]["problems"])
    assert ADVICE["not described"] in evidence["next"]
