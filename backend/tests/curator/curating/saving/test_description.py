"""The description, which the Curator only rewrites from a source's."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.saving.choices import chosen
from support.curating import (
    BARE_LA_ROCHELLE,
    LA_ROCHELLE,
    MUSEUM_LINK,
    curated,
    details,
    edit,
    ended,
    found,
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


def describing(*, words: str = "Signac La Rochelle", **details: Any) -> Script:
    return Script(
        [
            searching(words),
            saving(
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
    scripts.append(describing(description=REWRITTEN))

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
        ("A harbour with boats", f"It has no whole sentence. {SHORT}"),
        (
            "A harbour. " + "Boats lie at the quay " * 30 + ".",
            f"It has 672 characters. {SHORT}",
        ),
    ],
)
def test_a_description_has_at_least_two_sentences_that_fit(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    description: str,
    problem: str,
) -> None:
    script = describing(description=description)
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
                verdict="the same work",
                result=1,
                description=REWRITTEN,
                description_from=1,
            ),
            saving(description=REWRITTEN),
        ]
    )
    scripts.append(script)

    curated(client, signac)

    assert [answer["problem"] for answer in script.answers[1:]] == [
        "This result has no description. Write one only from a source's.",
        "Say which result the description is rewritten from.",
    ]
    assert details(client, signac)["description"] is None


def leaves_out_the_description(answer: dict[str, Any]) -> bool:
    """Tell whether a save was kept without its description, and the Curator told."""
    [changed] = answer["changed"]
    assert "saved" in answer
    assert "check_your_notes" in answer
    return "description" in changed and "not saved" in changed


def test_a_description_from_the_file_or_the_user_is_never_rewritten(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum
) -> None:
    welle = artwork_id(client, "Die Welle.jpg")
    edit(client, signac, {"description": "Mine."})
    from_file = describing(words="Die Welle", description=REWRITTEN)
    from_user = describing(words="La Rochelle", description=REWRITTEN)
    scripts.extend([from_user, from_file])

    curated(client, signac)
    museum.answers["/search"] = {"data": [{**LA_ROCHELLE, "title": "Die Welle"}]}
    curated(client, welle)

    for script in (from_file, from_user):
        assert leaves_out_the_description(script.answers[1])
    kept = {welle: "A wave, as the file tells it.", signac: "Mine."}
    for artwork, description in kept.items():
        work = details(client, artwork)
        assert work["description"] == description
        assert (work["year"], work["curation_status"]) == (1912, "curated")


def test_a_description_that_the_user_cleared_stays_empty(
    client: TestClient, scripts: list[Script], museum: Museum
) -> None:
    museum.answers["/search"] = {"data": [{**LA_ROCHELLE, "title": "Die Welle"}]}
    welle = artwork_id(client, "Die Welle.jpg")
    edit(client, welle, {"description": None})
    script = describing(description=REWRITTEN)
    scripts.append(script)

    curated(client, welle)

    assert leaves_out_the_description(script.answers[1])
    assert details(client, welle)["description"] is None


def test_a_description_of_the_curator_stays_when_only_what_is_missing_is_filled_in(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    other = "Boats lie in the harbour. The sky is light."
    left_out = describing(description=other)
    scripts.extend(
        [
            describing(description=REWRITTEN),
            left_out,
            describing(description=other),
        ]
    )
    curated(client, signac)

    curated(client, signac, chosen(["details"], again=False))

    assert leaves_out_the_description(left_out.answers[1])
    assert details(client, signac)["description"] == REWRITTEN

    curated(client, signac)

    assert details(client, signac)["description"] == other


def test_a_missing_description_is_filled_in_when_only_what_is_missing_is(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    scripts.append(describing(description=REWRITTEN))

    curated(client, signac, chosen(["details"], again=False))

    assert details(client, signac)["description"] == REWRITTEN


def test_a_description_that_the_user_writes_while_the_curator_is_busy_stays(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    # The Curator saved its own already, and the task is not done yet.
    script = describing(description=REWRITTEN)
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
            saving(description=REWRITTEN, description_from=0),
            saving(
                verdict="the same work",
                result=1,
                description=REWRITTEN,
                description_from=0,
            ),
        ]
    )
    scripts.append(script)

    curated(client, signac)

    only_the_match = "Rewrite a description only from the result that is the same work."
    without_match, of_another = (one["problem"] for one in script.answers[1:])
    assert without_match == only_the_match
    assert of_another.startswith(only_the_match)
    # What helps is a text about the match.
    assert f"find_description with {found(script, 1)}" in of_another
    assert details(client, signac)["description"] is None
