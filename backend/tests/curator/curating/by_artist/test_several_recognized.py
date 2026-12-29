"""Artwall recognizes a work in several results, which can be versions or copies of it:
the likeliest comes first, and the Curator chooses."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.curator.curating.advice import ADVICE
from artwall.curator.model.store import ModelStore
from support.by_artist import ARTIST, RIGHT, SEARCHED_TITLE
from support.curating import CHOSEN, curated, details, saving
from support.evidence import evidence_of, shown_with
from support.fake_source import Answer, Museum
from support.giving_up import without_pictures
from support.paintings import as_file, brushwork
from support.scripted_model import Calls, Script

VERSION = f"Isleworth {SEARCHED_TITLE}"
"""Another version, whose title has that of the work, and comes before it by the
alphabet."""
IN_FULL = 0
A_LITTLE_LESS = 50
MUCH_LESS = 200
"""How much of the right side is cut off: the more, the less close it is."""


def give_museum(museum: Museum, *works: tuple[str, int]) -> None:
    """Have the museum find works by the artist, each with a title and how much of the
    user's picture it lacks."""
    museum.answers["/search"] = Answer(
        {
            "data": [
                {
                    "id": number,
                    "title": title,
                    "artist_title": ARTIST,
                    "date_start": 1870 + number,
                    "short_description": f"<p>What the museum says of {title}.</p>",
                    "image_id": f"cut{number}",
                }
                for number, (title, _) in enumerate(works)
            ]
        }
    )
    for number, (_, cut) in enumerate(works):
        picture = brushwork(RIGHT).crop((0, 0, 960 - cut, 720))
        museum.answers[f"/pictures/cut{number}.jpg"] = Answer(as_file(picture))


def give_up(client: TestClient, scripts: list[Script], work: str) -> Script:
    script = Script([saving(), saving()])
    scripts.append(script)
    curated(client, work)
    return script


def titles(script: Script) -> list[str]:
    return [one["title"] for one in evidence_of(script)["recognized"]]


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ((SEARCHED_TITLE, IN_FULL), (VERSION, MUCH_LESS)),
        # The closest has another title.
        ((SEARCHED_TITLE, A_LITTLE_LESS), ("Alley in Moret", IN_FULL)),
        # Two versions with one title.
        ((SEARCHED_TITLE, A_LITTLE_LESS), (f"{SEARCHED_TITLE}.", MUCH_LESS)),
    ],
    ids=["a title with more", "another title", "one title"],
)
@pytest.mark.parametrize("turned", [False, True], ids=["found first", "found last"])
def test_the_likeliest_comes_first(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    museum_only: Museum,
    first: tuple[str, int],
    second: tuple[str, int],
    turned: bool,
) -> None:
    works = [second, first] if turned else [first, second]
    give_museum(museum_only, *works)

    script = give_up(client, scripts, winter)

    evidence = evidence_of(script)
    assert titles(script) == [first[0], second[0]]
    likeliest, other = evidence["recognized"]
    assert evidence["to_describe_it"]["about_result"] == likeliest["reference"]
    assert "description" not in likeliest
    assert other["description"] == f"What the museum says of {second[0]}."
    # Also when Artwall asks about it before the work is given up.
    asked = script.answers[0]
    assert f"picture of result {likeliest['reference']}" in asked["problem"]
    assert [one["title"] for one in asked["recognized"]] == titles(script)


def test_the_pictures_of_the_first_three_are_shown(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    cuts = (100, 0, 200, 50)
    give_museum(museum_only, *((f"{SEARCHED_TITLE} {'I' * cut}", cut) for cut in cuts))

    script = give_up(client, scripts, winter)

    evidence = evidence_of(script)
    recognized = evidence["recognized"]
    closeness = [one["closeness"] for one in recognized]
    assert closeness == sorted(closeness, reverse=True)
    assert len(recognized) == 4
    assert shown_with(script) == [
        "The picture of the user's work",
        *(
            f"The picture of the recognized result {one['reference']}"
            for one in recognized[:3]
        ),
    ]
    assert evidence["pictures_after_this"] == shown_with(script)
    assert evidence["next"] == (
        f"{ADVICE['recognized in several']} {ADVICE['described']} {ADVICE['then save']}"
    )


def test_a_model_without_pictures_hears_that_there_are_several(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    museum_only: Museum,
    model: ModelStore,
) -> None:
    without_pictures(model)
    give_museum(museum_only, (VERSION, MUCH_LESS), (SEARCHED_TITLE, IN_FULL))

    evidence = evidence_of(give_up(client, scripts, winter))

    assert evidence["next"].startswith(ADVICE["recognized in several"])
    assert "pictures_after_this" not in evidence


def test_a_description_is_only_rewritten_from_a_text_about_the_match(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    """Two recognized results by one artist can be two works, such as the Mona Lisa and
    the Isleworth Mona Lisa. The model hears how to get a text about the other."""
    give_museum(museum_only, (SEARCHED_TITLE, IN_FULL), (VERSION, MUCH_LESS))

    def save(script: Script) -> Calls:
        _, version = evidence_of(script)["recognized"]
        [text] = evidence_of(script)["to_describe_it"]["texts"]
        given: dict[str, Any] = {
            "verdict": "the same work",
            "notes": "The other version.",
            "result": version["reference"],
            "description": "Snow lies on the road. Sisley painted it at dusk.",
            "description_from": text["reference"],
        }
        return [("save_details", {**given, **CHOSEN})]

    script = Script([save])
    scripts.append(script)

    curated(client, winter)

    _, version = evidence_of(script)["recognized"]
    problem = script.answers[0]["problem"]
    assert "only from the result that is the same work" in problem
    assert f"find_description with {version['reference']}" in problem
    assert details(client, winter)["description"] is None
