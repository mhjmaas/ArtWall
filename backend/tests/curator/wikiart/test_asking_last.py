"""The Curator asks WikiArt only when the other sources have no match, because it
answers only so many requests in an hour."""

from __future__ import annotations

from fastapi.testclient import TestClient

from support.curating import curated, details, found, looking_at, saving, searching
from support.fake_source import Museum
from support.fake_wikiart import PORT, WikiArt, painting
from support.scripted_model import Script, Turn


def asking_wikiart(words: str) -> Turn:
    """A turn that searches WikiArt."""
    return [("search_wikiart", {"words": words})]


def test_a_work_that_only_wikiart_has_comes_from_there(
    client: TestClient, scripts: list[Script], signac: str, wikiart: WikiArt
) -> None:
    script = Script(
        [
            searching("Signac La Rochelle"),
            asking_wikiart("Signac La Rochelle"),
            looking_at(signac),
            saving(signac, verdict="the same work", result=0, notes="On WikiArt."),
        ]
    )
    scripts.append(script)

    assert curated(client, signac)["result"] == "curated"

    others, own, *_ = script.answers
    assert [one["source"] for one in others["sources"]] == ["Museum 1"]
    assert "search_wikiart" in others["wikiart"]
    [result] = own["sources"][0]["results"]
    assert (result["style"], result["artist"]) == ("Pointillism", "Paul Signac")
    work = details(client, signac)
    assert (work["title"], work["year"]) == ("Port of La Rochelle", 1921)
    assert work["origins"]["title"] == {
        "type": "source",
        "name": "WikiArt",
        "link": f"{wikiart.base}/en/paul-signac/port-of-la-rochelle-1921",
    }
    assert "Searched WikiArt for “Signac La Rochelle”" in work["curator_steps"]


def test_wikiart_is_not_asked_before_the_other_sources(
    client: TestClient, scripts: list[Script], signac: str, wikiart: WikiArt
) -> None:
    script = Script([asking_wikiart("Signac"), saving(signac)])
    scripts.append(script)

    curated(client, signac)

    assert script.answers[0] == {
        "problem": "Search the other sources first, with search_sources."
    }
    assert wikiart.asked == ["login"]


def test_asking_all_at_once_does_not_get_around_that(
    client: TestClient, scripts: list[Script], signac: str, wikiart: WikiArt
) -> None:
    """A model may call several tools in one turn, which run side by side."""
    both: Turn = [
        ("search_wikiart", {"words": "Signac"}),
        ("search_sources", {"words": "Signac"}),
    ]
    scripts.append(Script([list(reversed(both)), saving(signac)]))

    curated(client, signac)

    assert wikiart.asked == ["login"]


def test_as_the_only_source_it_is_asked_at_once(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum
) -> None:
    [own] = [
        one
        for one in client.get("/api/sources").json()["sources"]
        if one["name"] == "Museum 1"
    ]
    client.put(f"/api/sources/{own['id']}/enabled", json={"enabled": False})
    script = Script(
        [searching("Signac"), asking_wikiart("Signac La Rochelle"), saving(signac)]
    )
    scripts.append(script)

    curated(client, signac)

    assert script.answers[0]["sources"] == []
    assert "search_wikiart" in script.answers[0]["wikiart"]
    assert len(script.answers[1]["sources"][0]["results"]) == 1


def test_without_wikiart_the_curator_does_not_hear_of_it(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    client.put("/api/sources/wikiart/enabled", json={"enabled": False})
    script = Script([searching("Signac"), saving(signac)])
    scripts.append(script)

    curated(client, signac)

    assert "search_wikiart" not in script.offered[0]
    assert "wikiart" not in script.answers[0]
    assert "WikiArt" not in str(script.instructions[0])


def test_choosing_a_result_without_details_gets_them(
    client: TestClient, scripts: list[Script], signac: str, wikiart: WikiArt
) -> None:
    """So that the origin has its link."""
    wikiart.paintings = [
        PORT,
        painting(7, "La Rochelle", "Paul Signac", 1912),
        painting(
            8,
            "La Rochelle, Boats and Houses",
            "Paul Signac",
            1913,
            styles=["Pointillism"],
        ),
    ]
    script = Script(
        [
            searching("Signac La Rochelle"),
            asking_wikiart("Signac La Rochelle"),
            looking_at(signac, 2),
            saving(signac, verdict="the same work", result=2),
        ]
    )
    scripts.append(script)

    curated(client, signac)

    assert found(script, 2)
    # It hears what the source says about it, to save again with that.
    now_known = script.answers[-1]["result"]
    assert now_known["style"] == "Pointillism"
    assert now_known["link"].endswith("boats-and-houses-1913")
    work = details(client, signac)
    assert work["title"] == "La Rochelle, Boats and Houses"
    assert work["origins"]["title"]["link"].endswith("boats-and-houses-1913")
