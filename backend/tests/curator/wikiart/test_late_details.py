"""What WikiArt tells about a match only while it is saved, because it did not give the
details of the work before."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.curating import curated, details, edit, saving, searching
from support.fake_wikiart import DETAILS, WikiArt, painting
from support.scripted_model import Calls, Script

TOLD = "Signac shows the old harbour of La Rochelle in small dots of colour."


def in_wikiart(**given: Any) -> dict[str, Any]:
    """The painting as WikiArt has it."""
    return painting(11, "La Rochelle", "Paul Signac", 1921, description=TOLD, **given)


@pytest.fixture(autouse=True)
def only_in_wikiart(client: TestClient, wikiart: WikiArt) -> None:
    """WikiArt has the work, and the museum does not."""
    wikiart.paintings = [in_wikiart()]


@pytest.mark.parametrize(
    ("changes", "to_use"),
    [
        (
            {},
            (
                " To use its style or description, save the details again with"
                " everything else the same."
            ),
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
    wikiart: WikiArt,
    changes: dict[str, str],
    to_use: str,
) -> None:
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
    wikiart: WikiArt,
) -> None:
    """The Curator would not hear of it later, because the result has it by then."""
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
    wikiart: WikiArt,
) -> None:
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
    wikiart: WikiArt,
    wrong: dict[str, Any],
) -> None:
    """The source does not tell it again, and it comes only once."""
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
