"""The Curator looks in WikiArt for the description of a work that another source
found, when nothing else describes it."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.choices import Choices
from support.curating import (
    BARE_LA_ROCHELLE,
    curated,
    details,
    edit,
    found,
    looking_at,
    saving,
    searching,
)
from support.fake_source import Museum
from support.fake_wikiart import DETAILS, WikiArt, painting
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
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    """The work does not wait, as one without a match does."""
    limits = {"per_minute": 6_000, "per_hour": 1}  # Checking the keys took it.
    assert client.put("/api/sources/wikiart", json=limits).status_code == 200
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


def test_the_goal_tells_of_it_only_when_it_is_used(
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


@pytest.mark.parametrize(
    ("changes", "to_use"),
    [
        (
            {},
            " To use its style or description, save the details again with"
            " everything else the same.",
        ),
        (
            {"description": "Mine."},
            " To use its style, save the details again with everything else the same.",
        ),
        ({"description": "Mine.", "style": "Cubism"}, ""),
    ],
)
def test_a_source_that_tells_more_later_is_no_reason_to_save_what_stays(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    museum: Museum,
    wikiart: WikiArt,
    changes: dict[str, str],
    to_use: str,
) -> None:
    museum.answers["/search"] = {"data": []}
    if changes:
        edit(client, signac, changes)
    save = saving(verdict="the same work", result=0)

    def save_once_it_answers(script: Script) -> Calls:
        wikiart.broken.clear()
        assert callable(save)
        return save(script)

    # Without the details of the work, the search finds only what it is.
    wikiart.paintings = [in_wikiart(styles=["Pointillism"])]
    wikiart.broken.add(DETAILS)
    search = [("search_sources", {"where": "wikiart", "words": "La Rochelle"})]
    script = Script([searching("Signac"), search, save_once_it_answers])
    scripts.append(script)

    curated(client, signac)

    saved = script.answers[2]
    assert saved["result"]["description"] == TOLD
    assert saved["more"] == "The source tells more about this result now." + to_use


def test_a_style_that_a_source_tells_only_while_saving_comes_with_the_refusal(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    museum: Museum,
    wikiart: WikiArt,
) -> None:
    """The Curator would not hear of it later, because the result has it by then."""
    museum.answers["/search"] = {"data": []}
    wikiart.paintings = [in_wikiart(styles=["Pointillism"])]
    wikiart.broken.add(DETAILS)
    match = {"verdict": "the same work", "result": 0}

    def save_once_it_answers(script: Script) -> Calls:
        wikiart.broken.clear()
        save = saving(**match, style=None)
        assert callable(save)
        return save(script)

    search = [("search_sources", {"where": "wikiart", "words": "La Rochelle"})]
    mapped = saving(**match, style="Neo-Impressionism", style_from=0)
    script = Script([searching("Signac"), search, save_once_it_answers, mapped])
    scripts.append(script)

    curated(client, signac)

    refused = script.answers[2]
    assert "This work would have no style." in refused["problem"]
    assert refused["result"]["style"] == "Pointillism"
    work = details(client, signac)
    assert work["style"] == "Neo-Impressionism"
    assert work["origins"]["style"]["name"] == "WikiArt"
    # Saving again asks for nothing: once while it was broken, and once for saving.
    assert wikiart.asked.count("Painting") == 2


def test_what_a_source_tells_only_while_saving_comes_with_a_refused_description(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    museum: Museum,
    wikiart: WikiArt,
) -> None:
    museum.answers["/search"] = {"data": []}
    wikiart.broken.add(DETAILS)
    short = {"description": "A harbour.", "description_from": 0}

    def save_once_it_answers(script: Script) -> Calls:
        wikiart.broken.clear()
        save = saving(verdict="the same work", result=0, **short)
        assert callable(save)
        return save(script)

    search = [("search_sources", {"where": "wikiart", "words": "La Rochelle"})]
    script = Script([searching("Signac"), search, save_once_it_answers])
    scripts.append(script)

    curated(client, signac)

    refused = script.answers[2]
    assert refused["problem"].startswith(
        "It has 1 sentence. Write two to four sentences"
    )
    assert refused["result"]["description"] == TOLD


@pytest.mark.parametrize(
    "wrong",
    [
        {"style": "Pointillism"},
        {"tags": ["dots"]},
        {"collections": ["Ports"]},
        {
            "description": "One sentence.",
            "description_from": 0,
        },
    ],
    ids=["style", "tags", "collections", "description"],
)
def test_what_a_source_tells_late_comes_with_the_next_answer_whatever_that_is(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    museum: Museum,
    wikiart: WikiArt,
    wrong: dict[str, Any],
) -> None:
    """The source does not tell it again, and it comes only once."""
    museum.answers["/search"] = {"data": []}
    wikiart.paintings = [in_wikiart(styles=["Pointillism"])]
    wikiart.broken.add(DETAILS)
    match = {"verdict": "the same work", "result": 0}

    def save_once_it_answers(script: Script) -> Calls:
        wikiart.broken.clear()
        save = saving(**match, **wrong)
        assert callable(save)
        return save(script)

    search = [("search_sources", {"where": "wikiart", "words": "La Rochelle"})]
    script = Script(
        [searching("Signac"), search, save_once_it_answers, saving(**match)]
    )
    scripts.append(script)

    curated(client, signac)

    _, _, first, second = script.answers
    assert "problem" in first or "changed" in first
    assert first["result"]["style"] == "Pointillism"
    assert "saved" in second
    assert "result" not in second
