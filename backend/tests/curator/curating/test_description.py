"""The description, which the Curator only rewrites from a source's."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.choices import chosen
from support.curating import (
    BARE_LA_ROCHELLE,
    LA_ROCHELLE,
    MUSEUM_LINK,
    curated,
    details,
    edit,
    ended,
    saving,
    searching,
    start,
)
from support.curator_runs import artwork_id
from support.fake_source import Museum
from support.frame_requests import wait_until
from support.scripted_model import Script

REWRITTEN = (
    "A harbour at La Rochelle, painted in small dots of colour. Boats lie at the"
    " quay under a light sky."
)
SHORT = "Write two to four sentences, at most 500 characters."


@pytest.fixture
def art_root(art_root: Path) -> Path:
    """The art root, with a description of Die Welle in its file."""
    (art_root / "Seascapes" / "Die Welle.json").write_text(
        json.dumps({"description": "A wave, as the file tells it."})
    )
    return art_root


def describing(
    artwork: str, *, words: str = "Signac La Rochelle", **details: Any
) -> Script:
    return Script(
        [
            searching(words),
            saving(
                artwork,
                verdict="the same work",
                result=0,
                description_from=0,
                **details,
            ),
        ]
    )


def test_a_description_is_rewritten_from_the_sources_and_names_both(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    scripts.append(describing(signac, description=REWRITTEN))

    curated(client, signac)

    work = details(client, signac)
    assert work["description"] == REWRITTEN
    assert work["origins"]["description"] == {
        "type": "curator",
        "name": "Museum 1",
        "link": MUSEUM_LINK.format(1),
    }


@pytest.mark.parametrize(
    ("description", "problem"),
    [
        ("A harbour at La Rochelle.", f"It has 1 sentence. {SHORT}"),
        ("One. Two. Three. Four. Five.", f"It has 5 sentences. {SHORT}"),
        (
            "A harbour. " + "Boats lie at the quay " * 30 + ".",
            f"It has 672 characters. {SHORT}",
        ),
    ],
)
def test_a_description_has_two_to_four_sentences(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    description: str,
    problem: str,
) -> None:
    script = describing(signac, description=description)
    scripts.append(script)

    curated(client, signac)

    assert script.answers[-1]["problem"] == problem
    assert details(client, signac)["description"] is None


def test_without_a_description_from_a_source_there_is_none(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum
) -> None:
    museum.answers["/search"] = {"data": [LA_ROCHELLE, BARE_LA_ROCHELLE]}
    script = Script(
        [
            searching("Signac La Rochelle"),
            saving(
                signac,
                verdict="the same work",
                result=1,
                description=REWRITTEN,
                description_from=1,
            ),
            saving(signac, description=REWRITTEN),
        ]
    )
    scripts.append(script)

    curated(client, signac)

    assert [answer["problem"] for answer in script.answers[1:]] == [
        "This result has no description. Write one only from a source's.",
        "Say which result the description is rewritten from.",
    ]
    assert details(client, signac)["description"] is None


FROM_THE_FILE = (
    "The description of this work is from its file, which is never rewritten."
)
FROM_THE_USER = "The user wrote or cleared the description of this work, so it stays."
NOT_MISSING = "This work has a description, and you only fill in what is missing."
SAVE_WITHOUT = (
    " Save the details again without a description, with notes that do not mention one."
)


def describing_and_saving_again(artwork: str, words: str) -> Script:
    """A model that saves a description with its notes, and then the same match
    without one."""
    script = describing(
        artwork, words=words, description=REWRITTEN, notes="Rewrote it."
    )
    script.turns.append(
        saving(artwork, verdict="the same work", result=0, notes="Found the year.")
    )
    return script


def test_a_description_from_the_file_or_the_user_is_never_rewritten(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum
) -> None:
    welle = artwork_id(client, "Die Welle.jpg")
    edit(client, signac, {"description": "Mine."})
    from_file = describing_and_saving_again(welle, "Die Welle")
    from_user = describing_and_saving_again(signac, "La Rochelle")
    scripts.extend([from_user, from_file])

    curated(client, signac)
    museum.answers["/search"] = {"data": [{**LA_ROCHELLE, "title": "Die Welle"}]}
    curated(client, welle)

    for script, why in ((from_file, FROM_THE_FILE), (from_user, FROM_THE_USER)):
        assert script.answers[1] == {"problem": why + SAVE_WITHOUT}
    kept = {welle: "A wave, as the file tells it.", signac: "Mine."}
    for artwork, description in kept.items():
        work = details(client, artwork)
        assert work["description"] == description
        assert work["curators_notes"].startswith("Found the year.")
        assert (work["year"], work["curation_status"]) == (1912, "curated")


def test_a_description_that_the_user_cleared_stays_empty(
    client: TestClient, scripts: list[Script]
) -> None:
    welle = artwork_id(client, "Die Welle.jpg")
    edit(client, welle, {"description": None})
    script = describing(welle, description=REWRITTEN)
    scripts.append(script)

    curated(client, welle)

    assert script.answers[1] == {"problem": FROM_THE_USER + SAVE_WITHOUT}
    assert details(client, welle)["description"] is None


def test_a_description_of_the_curator_stays_when_only_what_is_missing_is_filled_in(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    other = "Boats lie in the harbour. The sky is light."
    refused = describing(signac, description=other)
    scripts.extend(
        [
            describing(signac, description=REWRITTEN),
            refused,
            describing(signac, description=other),
        ]
    )
    curated(client, signac)

    curated(client, signac, chosen(["details"], again=False))

    assert refused.answers[1] == {"problem": NOT_MISSING + SAVE_WITHOUT}
    assert details(client, signac)["description"] == REWRITTEN

    curated(client, signac)

    assert details(client, signac)["description"] == other


def test_a_missing_description_is_filled_in_when_only_what_is_missing_is(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    scripts.append(describing(signac, description=REWRITTEN))

    curated(client, signac, chosen(["details"], again=False))

    assert details(client, signac)["description"] == REWRITTEN


def test_a_description_that_the_user_writes_while_the_curator_is_busy_stays(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    # The Curator saved its own already, and the task is not done yet.
    script = describing(signac, description=REWRITTEN)
    script.turns.append([("read_artwork", {"id": signac})])
    script.hold_before = 3
    scripts.append(script)
    start(client, signac)
    wait_until(lambda: len(script.requests) == 3, "the Curator saved its details")

    edit(client, signac, {"description": "Mine."})
    script.gate.set()
    ended(client, signac)

    assert "saved" in script.answers[1]
    assert details(client, signac)["description"] == "Mine."


def test_a_description_comes_only_from_the_match(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum
) -> None:
    museum.answers["/search"] = {"data": [LA_ROCHELLE, BARE_LA_ROCHELLE]}
    script = Script(
        [
            searching("Signac La Rochelle"),
            saving(signac, description=REWRITTEN, description_from=0),
            saving(
                signac,
                verdict="the same work",
                result=1,
                description=REWRITTEN,
                description_from=0,
            ),
        ]
    )
    scripts.append(script)

    curated(client, signac)

    assert [answer["problem"] for answer in script.answers[1:]] == [
        "Rewrite a description only from the result that is the same work."
    ] * 2
    assert details(client, signac)["description"] is None
