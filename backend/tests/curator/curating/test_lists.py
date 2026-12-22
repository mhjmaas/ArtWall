"""The style, tags, and collections that the Curator chooses from the user's lists."""

from __future__ import annotations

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
from support.fake_source import Museum
from support.list_requests import add, change
from support.scripted_model import Script

CURATOR = {"type": "curator"}


def test_a_style_that_a_source_names_is_mapped_to_one_of_the_users(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    scripts.append(
        Script(
            [
                searching("Signac La Rochelle"),
                saving(
                    signac,
                    verdict="the same work",
                    result=0,
                    style="neo-impressionism",
                    style_from=0,
                ),
            ]
        )
    )

    curated(client, signac)

    work = details(client, signac)
    assert work["style"] == "Neo-Impressionism"
    assert work["origins"]["style"] == {
        "type": "source",
        "name": "Museum 1",
        "link": MUSEUM_LINK.format(1),
    }


def test_without_a_match_the_curator_chooses_style_tags_and_collections(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    add(client, "collections", "Harbours and boats")
    scripts.append(
        Script(
            [
                saving(
                    signac,
                    style="Neo-Impressionism",
                    tags=["Harbour", "boats"],
                    collections=["Harbours and boats"],
                ),
            ]
        )
    )

    curated(client, signac)

    work = details(client, signac)
    assert work["style"] == "Neo-Impressionism"
    assert work["tags"] == ["harbour", "boats"]
    assert work["collections"] == ["Harbours and boats"]
    assert work["origins"]["style"] == CURATOR
    assert work["origins"]["tags"] == {"harbour": CURATOR, "boats": CURATOR}
    assert work["origins"]["collections"] == {"Harbours and boats": CURATOR}
    assert work["curation_status"] == "unable-to-match"


def test_only_entries_that_the_curator_may_use_are_accepted(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    change(client, "tags", name="boats", curator_may_use=False)
    script = Script(
        [
            saving(signac, style="Pointillism"),
            saving(signac, tags=["boats"]),
            saving(signac, tags=["harbour"]),
        ]
    )
    scripts.append(script)

    curated(client, signac)

    refused = [answer["problem"] for answer in script.answers[:2]]
    assert refused == [
        (
            "“Pointillism” is not in your styles that you may use. Choose the"
            " closest one that is, or say in why_no_style why none fits. You can suggest"
            " a new one as well."
        ),
        (
            "“boats” is not in your tags that you may use. Choose others, or"
            " suggest a new one."
        ),
    ]
    work = details(client, signac)
    assert work["style"] == "Impressionism"
    assert work["tags"] == ["harbour"]


def test_a_style_comes_from_a_source_only_when_the_match_names_one(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum
) -> None:
    museum.answers["/search"] = {"data": [LA_ROCHELLE, BARE_LA_ROCHELLE]}
    script = Script(
        [
            searching("Signac La Rochelle"),
            saving(signac, style="Neo-Impressionism", style_from=0),
            saving(
                signac,
                verdict="the same work",
                result=1,
                style="Neo-Impressionism",
                style_from=0,
            ),
        ]
    )
    scripts.append(script)

    curated(client, signac)

    assert [answer["problem"] for answer in script.answers[1:]] == [
        (
            "A style comes from a source only when the result that is the same"
            " work names one. Otherwise choose it yourself, without style_from."
        )
    ] * 2
    assert details(client, signac)["style"] is None


def test_a_style_that_the_match_names_has_the_source_as_its_origin(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    """Also when the Curator does not say where it is from."""
    add(client, "styles", "Pointillism")
    match = saving(signac, verdict="the same work", result=0, style="pointillism")
    scripts.append(Script([searching("Signac La Rochelle"), match]))

    curated(client, signac)

    work = details(client, signac)
    assert work["style"] == "Pointillism"
    assert work["origins"]["style"]["name"] == "Museum 1"


def test_all_names_that_a_list_lacks_are_told_at_once(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = Script([saving(signac, tags=["Dots", "harbour", "small  boats", "Quay"])])
    scripts.append(script)

    curated(client, signac)

    assert script.answers[0]["problem"] == (
        "“Dots”, “small boats”, and “Quay” are not in your tags that you may use."
        " Choose others, or suggest a new one."
    )
