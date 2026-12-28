"""The Curator never changes what a user filled in, cleared, or removed."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from artwall.catalog.saving.choices import chosen
from support.curating import (
    curated,
    details,
    edit,
    ended,
    running,
    saving,
    searching,
    start,
)
from support.scripted_model import Script

USER = {"type": "user"}


def matching(**chosen_too: Any) -> Script:
    return Script(
        [
            searching("Signac La Rochelle"),
            saving(verdict="the same work", result=0, **chosen_too),
        ]
    )


def test_what_a_user_filled_in_or_cleared_stays(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    scripts.extend([matching(), matching()])
    curated(client, signac)
    edit(client, signac, {"title": "Harbour at La Rochelle", "year": None})

    curated(client, signac)

    work = details(client, signac)
    assert (work["title"], work["artist"], work["year"]) == (
        "Harbour at La Rochelle",
        "Paul Signac",
        None,
    )
    assert work["origins"]["title"] == USER
    assert work["origins"]["year"] == USER
    assert work["curation_status"] == "curated"


def test_the_curator_hears_which_fields_stay_and_can_correct_its_notes(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    edit(client, signac, {"title": "Harbour", "artist": "P. Signac", "style": "Cubism"})
    match = {"verdict": "the same work", "result": 0, "style": "Neo-Impressionism"}
    script = Script(
        [
            searching("Signac La Rochelle"),
            saving(**match, notes="Corrected the title and the artist."),
            saving(**match, notes="Found the year."),
        ]
    )
    scripts.append(script)

    curated(client, signac)

    assert script.answers[1] == {
        "saved": "Kept. The details are saved once you are done.",
        "changed": [
            (
                "The title, artist, and style of this work stay as they are, so yours"
                " are not saved."
            )
        ],
        "check_your_notes": (
            "Artwall did what “changed” tells. Only when your notes say something else,"
            " save the details again with everything else the same, and notes that are"
            " right."
        ),
    }
    work = details(client, signac)
    assert (work["title"], work["artist"], work["style"], work["year"]) == (
        "Harbour",
        "P. Signac",
        "Cubism",
        1912,
    )
    assert work["curators_notes"].startswith("Found the year.")


def test_the_curator_hears_what_is_not_missing_when_it_only_fills_in_the_rest(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = matching(style=None, tags=None)
    scripts.append(script)

    curated(client, signac, chosen(["details"], again=False))

    assert script.answers[1]["changed"] == [
        "The title of this work stays as it is, so yours is not saved."
    ]
    work = details(client, signac)
    assert (work["title"], work["artist"]) == ("Paul Signac La Rochelle", "Paul Signac")


def test_the_curator_hears_of_nothing_that_stays_when_all_is_saved(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = matching()
    scripts.append(script)

    curated(client, signac)

    assert script.answers[1] == {
        "saved": "Kept. The details are saved once you are done."
    }


def test_what_a_user_fills_in_while_the_curator_is_busy_stays(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = matching()
    script.hold_before = 1
    scripts.append(script)
    start(client, signac)
    running(client, signac)

    edit(client, signac, {"title": "Harbour at La Rochelle", "artist": "P. Signac"})
    script.gate.set()
    ended(client, signac)

    work = details(client, signac)
    assert (work["title"], work["artist"], work["year"]) == (
        "Harbour at La Rochelle",
        "P. Signac",
        1912,
    )
    assert work["origins"]["artist"] == USER


def test_a_tag_or_collection_that_a_user_removed_is_not_added_again(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    tagging = Script([saving(tags=["harbour", "boats"])])
    scripts.append(tagging)
    curated(client, signac)
    edit(client, signac, {"tags": ["boats"]})

    again = Script(tagging.turns)
    scripts[:] = [again]
    curated(client, signac)

    assert details(client, signac)["tags"] == ["boats"]
    assert again.answers[0]["changed"] == [
        "The user took “harbour” off this work, so Artwall left that out."
    ]
