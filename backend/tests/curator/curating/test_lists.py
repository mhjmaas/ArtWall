"""The style, tags, and collections that the Curator chooses from the user's lists."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from support.curating import (
    BARE_LA_ROCHELLE,
    LA_ROCHELLE,
    MUSEUM_LINK,
    curated,
    details,
    edit,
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


def test_a_style_that_is_not_in_the_lists_is_refused(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = Script([saving(style="Pointillism"), saving(style="impressionism")])
    scripts.append(script)

    curated(client, signac)

    assert script.answers[0]["problem"] == (
        "“Pointillism” is not in the styles that you may use. Choose the closest one"
        " that is, or say in why_no_style why none fits. You can suggest a new one as"
        " well."
    )
    assert details(client, signac)["style"] == "Impressionism"


def test_a_style_that_would_not_be_saved_is_not_refused(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    edit(client, signac, {"style": "Cubism"})
    script = Script([saving(style="Pointillism")])
    scripts.append(script)

    curated(client, signac)

    assert script.answers[0]["changed"] == [
        "The style of this work stays as it is, so yours is not saved."
    ]
    assert details(client, signac)["style"] == "Cubism"


def test_tags_and_collections_that_it_may_not_use_are_left_out_and_told(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    add(client, "collections", "Quiet Evenings")
    change(client, "tags", name="boats", curator_may_use=False)
    script = Script(
        [
            saving(
                tags=["Dots", "Harbour", "boats", "small  waves"],
                collections=["quiet evenings", "Ports"],
            )
        ]
    )
    scripts.append(script)

    curated(client, signac)

    [answer] = script.answers
    assert "saved" in answer
    assert answer["changed"] == [
        (
            "“Dots”, “boats”, and “small waves” are not in the tags that you may use,"
            " so Artwall left them out."
        ),
        "“Ports” is not in the collections that you may use, so Artwall left it out.",
    ]
    assert "check_your_notes" in answer
    work = details(client, signac)
    assert work["tags"] == ["harbour"]
    assert work["collections"] == ["Quiet Evenings"]


def test_when_no_tag_is_left_it_is_asked_for_those_that_fit(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = Script([saving(tags=["Dots"]), saving()])
    scripts.append(script)

    curated(client, signac)

    assert "“Dots” is not in the tags" in script.answers[0]["changed"][0]
    assert "tags_missing" in script.answers[0]
    assert details(client, signac)["tags"] == ["harbour"]


def test_what_was_left_out_is_told_with_a_question_too(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = Script([saving(tags=["Dots"], style=None), saving()])
    scripts.append(script)

    curated(client, signac)

    asked = script.answers[0]
    assert "This work would have no style." in asked["problem"]
    assert "“Dots” is not in the tags" in asked["changed"][0]
    assert "check_your_notes" not in asked


@pytest.mark.parametrize("result", [None, 1], ids=["no match", "another result"])
def test_a_style_from_a_result_that_is_not_the_match_is_the_curators_own(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    museum: Museum,
    result: int | None,
) -> None:
    museum.answers["/search"] = {"data": [LA_ROCHELLE, BARE_LA_ROCHELLE]}
    match = {"verdict": "the same work", "result": result} if result else {}
    script = Script(
        [
            searching("Signac La Rochelle"),
            saving(**match, style="Neo-Impressionism", style_from=0),
        ]
    )
    scripts.append(script)

    curated(client, signac)

    assert "saved" in script.answers[1]
    assert script.answers[1]["changed"] == [
        (
            "The result that you gave as style_from is not the match, or names no"
            " style, so the style counts as your own choice."
        )
    ]
    work = details(client, signac)
    assert work["style"] == "Neo-Impressionism"
    assert work["origins"]["style"] == CURATOR


def test_a_style_that_the_match_names_has_the_source_as_its_origin(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    """Also when the Curator does not say where it is from."""
    add(client, "styles", "Pointillism")
    match = saving(verdict="the same work", result=0, style="pointillism")
    scripts.append(Script([searching("Signac La Rochelle"), match]))

    curated(client, signac)

    work = details(client, signac)
    assert work["style"] == "Pointillism"
    assert work["origins"]["style"]["name"] == "Museum 1"
