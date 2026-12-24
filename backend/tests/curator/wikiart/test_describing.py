"""The Curator looks in WikiArt for the description of a work that another source
found, when nothing else describes it."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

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
from support.fake_wikiart import WikiArt, painting
from support.scripted_model import Calls, Script, Turn

REWRITTEN = "The old harbour of La Rochelle. Signac painted it in dots of colour."
TOLD = "Signac shows the old harbour of La Rochelle in small dots of colour."


def reading(script: Script) -> Calls:
    """A turn that looks for a description of the first result."""
    return [("find_description", {"reference": found(script)})]


def in_wikiart(number: int = 11, year: int = 1921, **given: Any) -> dict[str, Any]:
    """A painting of WikiArt with the title of the museum's."""
    told = {"description": TOLD, **given}
    return painting(number, "La Rochelle", "Paul Signac", year, **told)


@pytest.fixture(autouse=True)
def bare_match(museum: Museum, client: TestClient, wikiart: WikiArt) -> None:
    """The museum has the work, from 1921, without a description."""
    museum.answers["/search"] = {"data": [BARE_LA_ROCHELLE]}
    wikiart.paintings = [in_wikiart()]


def works(script: Script) -> list[dict[str, Any]]:
    """Return what find_description answered."""
    [answer] = [
        one["texts"]
        for one in script.answers
        if isinstance(one, dict) and "texts" in one
    ]
    return list(answer)


def looking_at_both(artwork: str) -> Turn:
    """A turn that looks at the user's picture and at that of WikiArt's work."""

    def calls(script: Script) -> Calls:
        return [
            ("look_at_picture", {"of": artwork}),
            ("look_at_picture", {"of": works(script)[0]["reference"]}),
        ]

    return calls


def describing() -> Turn:
    """A turn that saves the museum's result, described from WikiArt."""

    def calls(script: Script) -> Calls:
        save = saving(
            verdict="the same work",
            result=0,
            description=REWRITTEN,
            description_from=works(script)[0]["reference"],
        )
        assert callable(save)
        return save(script)

    return calls


def test_a_match_is_described_from_wikiart(
    client: TestClient, scripts: list[Script], signac: str, wikiart: WikiArt
) -> None:
    script = Script([searching("Signac"), reading, describing()])
    scripts.append(script)

    assert curated(client, signac)["result"] == "curated"

    [one] = works(script)
    assert one["text"] == TOLD
    assert "may_be_another_work" not in one
    work = details(client, signac)
    assert work["description"] == REWRITTEN
    assert work["origins"]["description"] == {
        "type": "curator",
        "name": "WikiArt",
        "link": f"{wikiart.base}/en/paul-signac/la-rochelle-1921",
    }
    # The facts are still those of the match.
    assert work["origins"]["title"]["name"] == "Museum 1"
    assert (
        "Looked for a description of “La Rochelle” in WikiArt" in work["curator_steps"]
    )
    assert wikiart.asked == ["login", "PaintingSearch", "Painting"]


def test_it_reads_about_a_result_whose_reference_has_text_around_it(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    def reading_about(script: Script) -> Calls:
        reference = f"{found(script)} — La Rochelle (1921)"
        return [("find_description", {"reference": reference})]

    scripts.append(Script([searching("Signac"), reading_about, describing()]))

    curated(client, signac)

    assert details(client, signac)["description"] == REWRITTEN


@pytest.mark.parametrize(
    "paintings",
    [
        [in_wikiart(year=1912)],
        [in_wikiart(), in_wikiart(12, 1927, description="")],
        [painting(13, "La Rochelle, the Port", "Paul Signac", 1921, description=TOLD)],
    ],
    ids=["another year", "two with the title", "another title"],
)
def test_what_may_be_another_work_needs_a_look(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    wikiart: WikiArt,
    paintings: list[dict[str, Any]],
) -> None:
    wikiart.paintings = paintings
    save = describing()
    script = Script([searching("Signac"), reading, save, looking_at_both(signac), save])
    scripts.append(script)

    curated(client, signac)

    assert works(script)[0]["may_be_another_work"] is True
    assert "can be another one" in script.answers[2]["problem"]
    assert "saved" in script.answers[-1]
    assert details(client, signac)["description"] == REWRITTEN


def test_a_work_by_another_artist_is_left_out(
    client: TestClient, scripts: list[Script], signac: str, wikiart: WikiArt
) -> None:
    wikiart.paintings = [
        painting(
            14, "La Rochelle", "Paul Signac Junior", 1921, description="Another one."
        )
    ]
    script = Script([searching("Signac"), reading, saving()])
    scripts.append(script)

    curated(client, signac)

    assert works(script) == []


def test_without_room_in_the_hour_the_match_is_saved(
    client: TestClient, scripts: list[Script], signac: str, wikiart: WikiArt
) -> None:
    """The work does not wait for a description, also when its match is not
    confirmed."""
    wikiart.limit_reached = True
    script = Script(
        [
            searching("Signac"),
            reading,
            looking_at(signac),
            saving(verdict="the same work", result=0),
        ]
    )
    scripts.append(script)

    assert curated(client, signac)["result"] == "curated"

    [problem] = script.answers[1]["problems"]
    assert "WikiArt was asked as often as it allows in an hour" in problem
    assert works(script) == []
    assert details(client, signac)["title"] == "La Rochelle"


def test_a_reference_that_was_not_found_is_refused(
    client: TestClient, scripts: list[Script], signac: str, wikiart: WikiArt
) -> None:
    script = Script([[("find_description", {"reference": "made-up"})], saving()])
    scripts.append(script)

    curated(client, signac)

    assert script.answers[0] == {
        "problem": "There is no found result with this reference."
    }
    assert wikiart.asked == ["login"]
