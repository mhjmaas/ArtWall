"""The description, which the Curator only rewrites from a source's."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from support.curating import (
    BARE_LA_ROCHELLE,
    LA_ROCHELLE,
    MUSEUM_LINK,
    curated,
    details,
    saving,
    searching,
)
from support.curator_runs import artwork_id
from support.fake_source import Museum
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


def describing(artwork: str, **details: Any) -> Script:
    return Script(
        [
            searching("Signac La Rochelle"),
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
        ("A harbour at La Rochelle.", SHORT),
        ("One. Two. Three. Four. Five.", SHORT),
        ("A harbour. " + "Boats lie at the quay " * 30 + ".", SHORT),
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


def test_a_description_from_the_file_or_the_user_is_never_rewritten(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    welle = artwork_id(client, "Die Welle.jpg")
    client.patch(f"/api/art/{quote(signac, safe='')}", json={"description": "Mine."})
    scripts.extend(
        [
            describing(welle, description=REWRITTEN),
            describing(signac, description=REWRITTEN),
        ]
    )

    curated(client, welle)
    curated(client, signac)

    assert details(client, welle)["description"] == "A wave, as the file tells it."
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
