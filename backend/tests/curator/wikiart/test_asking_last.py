"""The Curator asks WikiArt only when the other sources have no match, because it
answers only so many requests in an hour."""

from __future__ import annotations

from fastapi.testclient import TestClient

from artwall.catalog.saving.choices import Choices
from artwall.core.codes import told
from support.curating import curated, details, found, looking_at, saving, searching
from support.evidence import evidence_of, tell_nothing
from support.fake_source import Museum
from support.fake_wikiart import PORT, WikiArt, painting
from support.scripted_model import Script, Turn


def asking_wikiart(words: str) -> Turn:
    """A turn that searches WikiArt."""
    return [("search_sources", {"where": "wikiart", "words": words})]


def test_a_work_that_only_wikiart_has_comes_from_there(
    client: TestClient, scripts: list[Script], signac: str, wikiart: WikiArt
) -> None:
    script = Script(
        [
            searching("Signac La Rochelle"),
            asking_wikiart("Signac La Rochelle"),
            looking_at(signac),
            saving(verdict="the same work", result=0, notes="On WikiArt."),
        ]
    )
    scripts.append(script)

    assert curated(client, signac)["result"] == "curated"

    others, own, *_ = script.answers
    assert [one["source"] for one in others["sources"]] == ["Museum 1"]
    assert others["not_searched"] == ["wikiart"]
    assert "not_searched" in others["next"]
    [result] = own["sources"][0]["results"]
    assert (result["style"], result["artist"]) == ("Pointillism", "Paul Signac")
    work = details(client, signac)
    assert (work["title"], work["year"]) == ("Port of La Rochelle", 1921)
    assert work["origins"]["title"] == {
        "type": "source",
        "name": "WikiArt",
        "link": f"{wikiart.base}/en/paul-signac/port-of-la-rochelle-1921",
    }
    assert (
        told("source-searched", source="WikiArt", words="Signac La Rochelle")
        in work["curator_steps"]
    )


def test_wikiart_is_not_asked_before_the_other_sources(
    client: TestClient, scripts: list[Script], signac: str, wikiart: WikiArt
) -> None:
    tell_nothing(client, signac)
    script = Script([asking_wikiart("Signac"), saving()])
    scripts.append(script)

    curated(client, signac)

    assert script.answers[0] == {
        "problem": "Use search_sources with “sources” as where first."
    }
    assert wikiart.asked == ["login"]


def test_after_what_artwall_searched_it_can_be_asked_at_once(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = Script([asking_wikiart("Signac La Rochelle"), saving()])
    scripts.append(script)

    curated(client, signac)

    assert evidence_of(script)["not_searched"] == ["wikiart"]
    assert len(script.answers[0]["sources"][0]["results"]) == 1


def test_asking_all_at_once_does_not_get_around_that(
    client: TestClient, scripts: list[Script], signac: str, wikiart: WikiArt
) -> None:
    """A model may call several tools in one turn, which run side by side."""
    tell_nothing(client, signac)
    both: Turn = [
        ("search_sources", {"where": "wikiart", "words": "Signac"}),
        ("search_sources", {"words": "Signac"}),
    ]
    scripts.append(Script([list(reversed(both)), saving()]))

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
    script = Script([searching("Signac La Rochelle"), saving()])
    scripts.append(script)

    curated(client, signac)

    [own] = script.answers[0]["sources"]
    assert (own["source"], len(own["results"])) == ("WikiArt", 1)
    assert script.parameters["search_sources"]["properties"]["where"]["enum"] == [
        "wikiart"
    ]


def test_without_wikiart_the_curator_does_not_hear_of_it(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    client.put("/api/sources/wikiart/enabled", json={"enabled": False})
    script = Script([searching("Signac"), saving()])
    scripts.append(script)

    curated(client, signac)

    assert "wikiart" not in str(script.parameters).lower()
    assert "wikiart" not in str(script.answers).lower()
    assert "WikiArt" not in str(script.instructions[0])


def test_the_goal_tells_to_ask_it_only_when_that_can_be_done(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    on, off, lists = (Script([saving()]) for _ in range(3))
    scripts.extend([on, off, lists])

    curated(client, signac)
    client.put("/api/sources/wikiart/enabled", json={"enabled": False})
    curated(client, signac)
    client.put("/api/sources/wikiart/enabled", json={"enabled": True})
    curated(client, signac, Choices(parts=frozenset({"style"})))

    assert "each other place that they offer as where" in str(on.instructions[0])
    assert "wikiart" in str(on.parameters)
    for script in (off, lists):
        assert "as where" not in str(script.instructions[0])
        assert "WikiArt" not in str(script.instructions[0])
        assert "wikiart" not in str(script.parameters).lower()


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
            saving(verdict="the same work", result=2),
        ]
    )
    scripts.append(script)

    curated(client, signac)

    assert found(script, 2)
    # It hears what the source says about it, to save again with that.
    now_known = script.answers[-1]["result"]
    assert now_known["style"] == "Pointillism"
    work = details(client, signac)
    assert work["title"] == "La Rochelle, Boats and Houses"
    assert work["origins"]["title"]["link"].endswith("boats-and-houses-1913")
