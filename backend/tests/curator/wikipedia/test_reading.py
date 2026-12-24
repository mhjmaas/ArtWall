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
from support.evidence import tell_nothing
from support.fake_source import Museum
from support.fake_wikiart import SEARCH as WIKIART_SEARCH
from support.fake_wikiart import WikiArt, painting
from support.fake_wikidata import Wikidata
from support.scripted_model import Calls, Script, Turn
from support.wikiart_requests import give_keys

REWRITTEN = "The old harbour of La Rochelle. Signac painted it in dots of colour."


def reading(number: int = 0) -> Turn:
    """A turn that reads about a result that was found."""

    def calls(script: Script) -> Calls:
        return [("find_description", {"reference": found(script, number)})]

    return calls


def texts(script: Script) -> list[dict[str, Any]]:
    """Return what find_description answered."""
    [found] = [
        one["texts"]
        for one in script.answers
        if isinstance(one, dict) and "texts" in one
    ]
    return list(found)


def from_article(**given: Any) -> Turn:
    """A turn that saves the first result, described from the article."""

    def calls(script: Script) -> Calls:
        article = texts(script)[0]["reference"]
        save = saving(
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
    script = Script([searching("Signac La Rochelle"), reading(), from_article()])
    scripts.append(script)

    assert curated(client, signac)["result"] == "curated"

    [text] = texts(script)
    assert "old harbour" in text["text"]
    assert (text["title"], text["language"]) == ("La Rochelle (Signac)", "en")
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
        return [("find_description", {"reference": reference})]

    script = Script([searching("Signac La Rochelle"), reading_about, from_article()])
    scripts.append(script)

    curated(client, signac)

    assert details(client, signac)["description"] == REWRITTEN


def test_the_article_as_the_match_stands_for_its_result(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    """A model may mix them up, and the facts must not come from Wikipedia then."""

    def save(script: Script) -> Calls:
        turn = from_article(result=texts(script)[0]["reference"])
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
        [searching("Signac La Rochelle"), reading(), from_article(result=1)]
    )
    scripts.append(script)

    curated(client, signac)

    problem = script.answers[-1]["problem"]
    assert problem.startswith(
        "Rewrite a description only from the result that is the same work."
        f" Use find_description with {found(script, 1)}"
    )
    assert details(client, signac)["description"] is None


def test_a_result_without_an_article_is_told(
    client: TestClient, scripts: list[Script], signac: str, wikidata: Wikidata
) -> None:
    wikidata.articles.clear()
    script = Script([searching("Signac La Rochelle"), reading(), saving()])
    scripts.append(script)

    curated(client, signac)

    assert texts(script) == []
    assert "leave the description out" in script.answers[1]["next"]


def test_without_an_article_wikiart_comes_next(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    wikidata: Wikidata,
    wikiart: WikiArt,
) -> None:
    give_keys(client)
    wikidata.articles.clear()
    wikiart.paintings = [
        painting(1, "La Rochelle", "Paul Signac", 1912, description=REWRITTEN)
    ]
    script = Script([searching("Signac La Rochelle"), reading(), saving()])
    scripts.append(script)

    curated(client, signac)

    [text] = texts(script)
    assert (text["source"], text["text"]) == ("WikiArt", REWRITTEN)


def test_a_result_that_tells_enough_itself_is_not_looked_for_in_wikiart(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    museum: Museum,
    wikiart: WikiArt,
) -> None:
    """Its own text comes whole, because a search shortens it."""
    give_keys(client)
    whole = "Boats lie at the quay under a light sky. " * 20
    museum.answers["/search"] = {
        "data": [{**LA_ROCHELLE, "title": "Quay", "short_description": whole}]
    }
    script = Script([searching("Signac La Rochelle"), reading(1), saving()])
    scripts.append(script)

    curated(client, signac)

    shown = script.answers[0]["sources"][1]["results"][0]
    assert shown["description_is_shortened"] is True
    assert len(shown["description"]) <= 300
    [text] = texts(script)
    assert (text["reference"], text["text"]) == (shown["reference"], whole.strip())
    assert wikiart.asked_for(WIKIART_SEARCH) == []


def test_wikiarts_spent_hour_does_not_end_the_task(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    wikidata: Wikidata,
    wikiart: WikiArt,
) -> None:
    give_keys(client)
    limits = {"per_minute": 6_000, "per_hour": 1}  # Checking the keys took it.
    assert client.put("/api/sources/wikiart", json=limits).status_code == 200
    wikidata.articles.clear()
    script = Script([searching("Signac La Rochelle"), reading(), saving()])
    scripts.append(script)

    curated(client, signac)

    [problem] = script.answers[1]["problems"]
    assert "as often as it allows in an hour" in problem
    assert "saved" in script.answers[2] or "problem" in script.answers[2]
    assert wikiart.asked_for(WIKIART_SEARCH) == []


def test_a_reference_that_was_not_found_is_refused(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = Script([[("find_description", {"reference": "made-up"})], saving()])
    scripts.append(script)

    curated(client, signac)

    assert script.answers[0] == {
        "problem": "There is no found result with this reference."
    }


SEARCH: Turn = [
    ("search_sources", {"where": "wikipedia", "words": "Signac La Rochelle"})
]


def test_searching_it_comes_after_the_other_sources(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    tell_nothing(client, signac)
    script = Script([SEARCH, searching("Signac"), SEARCH, saving()])
    scripts.append(script)

    curated(client, signac)

    early, others, own, _ = script.answers
    assert early == {"problem": "Use search_sources with “sources” as where first."}
    assert others["not_searched"] == ["wikipedia"]
    assert "not_searched" not in own
    assert [one["source"] for one in own["sources"]] == ["Wikipedia"]


def test_searching_it_comes_after_wikiart_too(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    give_keys(client)
    wikiart: Turn = [("search_sources", {"where": "wikiart", "words": "nothing"})]
    script = Script([searching("nothing"), SEARCH, wikiart, SEARCH, saving()])
    scripts.append(script)

    curated(client, signac)

    assert script.answers[1] == {
        "problem": "Use search_sources with “wikiart” as where first."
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
    on, off, lists = (Script([saving()]) for _ in range(3))
    scripts.extend([on, off, lists])

    curated(client, signac)
    client.put("/api/sources/wikipedia/enabled", json={"enabled": False})
    curated(client, signac)
    client.put("/api/sources/wikipedia/enabled", json={"enabled": True})
    curated(client, signac, Choices(parts=frozenset({"style"})))

    assert "each other place that they offer as where" in str(on.instructions[0])
    assert "wikipedia" in str(on.parameters)
    for script in (off, lists):
        assert "as where" not in str(script.instructions[0])
        assert "Wikipedia" not in str(script.instructions[0])
        assert "wikipedia" not in str(script.parameters).lower()
