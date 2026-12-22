"""The Curator reads Wikipedia mainly for a better description of a work that another
source found, and searches it only when no other source has the work."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from artwall.catalog.choices import Choices
from support.curating import (
    LA_ROCHELLE,
    curated,
    details,
    found,
    looking_at,
    saving,
    searching,
)
from support.fake_source import Museum
from support.fake_wikidata import Wikidata
from support.scripted_model import Calls, Script, Turn
from support.wikiart_requests import give_keys

REWRITTEN = "The old harbour of La Rochelle. Signac painted it in dots of colour."


def reading(number: int = 0) -> Turn:
    """A turn that reads about a result that was found."""

    def calls(script: Script) -> Calls:
        return [("read_wikipedia", {"reference": found(script, number)})]

    return calls


def from_article(artwork: str, **given: Any) -> Turn:
    """A turn that saves the first result, described from the article."""

    def calls(script: Script) -> Calls:
        [article] = [
            one["reference"]
            for one in script.answers
            if isinstance(one, dict) and "text" in one
        ]
        save = saving(
            artwork,
            verdict="the same work",
            description=REWRITTEN,
            description_from=article,
            **{"result": 0, **given},
        )
        assert callable(save)
        return save(script)

    return calls


def test_a_match_is_described_from_its_article(
    client: TestClient, scripts: list[Script], signac: str, wikidata: Wikidata
) -> None:
    script = Script([searching("Signac La Rochelle"), reading(), from_article(signac)])
    scripts.append(script)

    assert curated(client, signac)["result"] == "curated"

    assert "old harbour" in script.answers[1]["text"]
    work = details(client, signac)
    assert work["description"] == REWRITTEN
    assert work["origins"]["description"] == {
        "type": "curator",
        "name": "Wikipedia",
        "link": f"{wikidata.base}/en.wikipedia/wiki/La_Rochelle_%28Signac%29",
    }
    # The facts are still those of the match.
    assert work["origins"]["title"]["name"] == "Wikidata"
    assert "Read about “La Rochelle” in Wikipedia" in work["curator_steps"]


def test_it_reads_about_a_result_whose_reference_has_text_around_it(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    def reading_about(script: Script) -> Calls:
        reference = f"{found(script)} — La Rochelle (1912)"
        return [("read_wikipedia", {"reference": reference})]

    script = Script(
        [searching("Signac La Rochelle"), reading_about, from_article(signac)]
    )
    scripts.append(script)

    curated(client, signac)

    assert details(client, signac)["description"] == REWRITTEN


def test_the_article_as_the_match_stands_for_its_result(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    """A model may mix them up, and the facts must not come from Wikipedia then."""

    def save(script: Script) -> Calls:
        turn = from_article(signac, result=script.answers[1]["reference"])
        assert callable(turn)
        return turn(script)

    scripts.append(Script([searching("Signac La Rochelle"), reading(), save]))

    curated(client, signac)

    work = details(client, signac)
    assert (work["artist"], work["year"]) == ("Paul Signac", 1912)
    assert work["origins"]["title"]["name"] == "Wikidata"
    assert work["origins"]["description"]["name"] == "Wikipedia"


def test_an_article_about_another_result_is_refused(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum
) -> None:
    museum.answers["/search"] = {"data": [LA_ROCHELLE]}
    script = Script(
        [searching("Signac La Rochelle"), reading(), from_article(signac, result=1)]
    )
    scripts.append(script)

    curated(client, signac)

    assert script.answers[-1]["problem"] == (
        "Rewrite a description only from the result that is the same work."
    )
    assert details(client, signac)["description"] is None


def test_a_result_without_an_article_is_told(
    client: TestClient, scripts: list[Script], signac: str, wikidata: Wikidata
) -> None:
    wikidata.articles.clear()
    script = Script([searching("Signac La Rochelle"), reading(), saving(signac)])
    scripts.append(script)

    curated(client, signac)

    assert script.answers[1]["article"] is None
    assert "leave the description out" in script.answers[1]["why"]


def test_without_an_article_wikiart_comes_next(
    client: TestClient, scripts: list[Script], signac: str, wikidata: Wikidata
) -> None:
    give_keys(client)
    wikidata.articles.clear()
    script = Script([searching("Signac La Rochelle"), reading(), saving(signac)])
    scripts.append(script)

    curated(client, signac)

    assert "read_wikiart" in script.answers[1]["why"]


def test_a_reference_that_was_not_found_is_refused(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = Script([[("read_wikipedia", {"reference": "made-up"})], saving(signac)])
    scripts.append(script)

    curated(client, signac)

    assert script.answers[0] == {
        "problem": "There is no found result with this reference."
    }


SEARCH: Turn = [("search_wikipedia", {"words": "Signac La Rochelle"})]


def test_searching_it_comes_after_the_other_sources(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = Script([SEARCH, searching("Signac"), SEARCH, saving(signac)])
    scripts.append(script)

    curated(client, signac)

    early, others, own, _ = script.answers
    assert early == {"problem": "Search the other sources first, with search_sources."}
    assert "read_wikipedia" in others["wikipedia"]
    assert [one["source"] for one in own["sources"]] == ["Wikipedia"]


def test_searching_it_comes_after_wikiart_too(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    give_keys(client)
    wikiart: Turn = [("search_wikiart", {"words": "nothing"})]
    script = Script([searching("nothing"), SEARCH, wikiart, SEARCH, saving(signac)])
    scripts.append(script)

    curated(client, signac)

    assert script.answers[1] == {
        "problem": "Search WikiArt first, with search_wikiart."
    }
    assert script.answers[3]["sources"][0]["source"] == "Wikipedia"


def test_a_work_that_only_wikipedia_has_comes_from_there(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    client.put("/api/sources/wikidata/enabled", json={"enabled": False})
    scripts.append(
        Script(
            [
                searching("Signac La Rochelle"),
                SEARCH,
                looking_at(signac),
                saving(
                    signac,
                    verdict="the same work",
                    result=0,
                    description=REWRITTEN,
                    description_from=0,
                ),
            ]
        )
    )

    assert curated(client, signac)["result"] == "curated"

    work = details(client, signac)
    assert (work["title"], work["artist"], work["year"]) == (
        "La Rochelle",
        "Paul Signac",
        1912,
    )
    assert work["origins"]["title"]["name"] == "Wikipedia"
    assert work["description"] == REWRITTEN


def test_the_goal_says_what_it_is_for_only_when_it_is_used(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    on, off, lists = (Script([saving(signac)]) for _ in range(3))
    scripts.extend([on, off, lists])

    curated(client, signac)
    client.put("/api/sources/wikipedia/enabled", json={"enabled": False})
    curated(client, signac)
    client.put("/api/sources/wikipedia/enabled", json={"enabled": True})
    curated(client, signac, Choices(parts=frozenset({"style"})))

    assert "mainly for more accurate descriptions" in str(on.instructions[0])
    assert {"read_wikipedia", "search_wikipedia"} <= set(on.offered[0])
    for script in (off, lists):
        assert "Wikipedia" not in str(script.instructions[0])
        assert "read_wikipedia" not in script.offered[0]
