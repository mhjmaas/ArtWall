"""A work that would end up without a style: the Curator has to choose one, or to say
why none fits."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.choices import Choices, chosen
from artwall.curator.curating.task import curating_task
from artwall.curator.curating.tool import Saved
from support.curating import curated, details, edit, saving, searching
from support.curator_runs import artwork_id
from support.fake_source import Museum
from support.list_requests import change, lists
from support.scripted_model import Script, Turn

WITHOUT = {"style": None, "why_no_style": None}
SUGGESTED = [
    {
        "list": "style",
        "name": "Pointillism",
        "what_belongs_here": "Painted in small dots of pure colour.",
    }
]


def without_style(artwork: str, **details: Any) -> Turn:
    """A turn that saves a work without a style, and without saying why."""
    return saving(artwork, **{**WITHOUT, **details})


def refused(answer: dict[str, Any]) -> bool:
    return "This work would have no style." in answer.get("problem", "")


@pytest.mark.parametrize("suggestions", [None, SUGGESTED], ids=["nothing", "a new one"])
def test_the_first_save_without_a_style_is_refused_and_one_with_a_reason_accepted(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    suggestions: list[dict[str, str]] | None,
) -> None:
    script = Script(
        [
            without_style(signac, suggestions=suggestions),
            without_style(
                signac,
                suggestions=suggestions,
                notes="Nothing clear.",
                why_no_style="It is a page of a\nletter.",
            ),
        ]
    )
    scripts.append(script)

    curated(client, signac)

    first, second = script.answers
    assert refused(first)
    assert "with everything else the same" in first["problem"]
    assert "the closest style in the lists" in first["problem"]
    assert "why_no_style" in first["problem"]
    assert "saved" in second
    work = details(client, signac)
    assert work["style"] is None
    assert (
        work["curators_notes"] == "Nothing clear. No style: It is a page of a letter."
    )
    assert work["curator_steps"][-2] == (
        "The details did not pass Artwall’s check, so the Curator corrects them"
    )


def test_a_match_without_a_style_is_refused_as_well_and_keeps_the_match(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum
) -> None:
    match = {"verdict": "the same work", "result": 0}
    script = Script(
        [
            searching("Signac La Rochelle"),
            without_style(signac, **match),
            without_style(signac, **match, style="Neo-Impressionism"),
        ]
    )
    scripts.append(script)

    curated(client, signac)

    assert refused(script.answers[1])
    work = details(client, signac)
    assert (work["style"], work["title"]) == ("Neo-Impressionism", "La Rochelle")
    assert work["origins"]["style"] == {"type": "curator"}
    assert museum.paths == ["/search"]


def test_it_is_refused_only_once_so_that_the_task_can_end(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = Script([without_style(signac), without_style(signac, why_no_style=" ")])
    scripts.append(script)

    curated(client, signac)

    assert [refused(answer) for answer in script.answers] == [True, False]
    work = details(client, signac)
    assert work["curation_status"] == "unable-to-match"
    assert work["curators_notes"] == "Nothing clear."


def test_the_reason_stays_in_notes_that_are_too_long(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    reason = "Nothing in the lists is close."
    long = {"notes": "Looked at it. " * 42, "why_no_style": reason}
    scripts.append(Script([without_style(signac, **long)]))

    curated(client, signac)

    notes = details(client, signac)["curators_notes"]
    assert len(notes) <= 600
    assert notes.endswith(f" it. No style: {reason}")


def test_a_refused_save_keeps_the_one_before_it(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = Script(
        [
            saving(signac, style="Impressionism", notes="Light and colour."),
            without_style(signac, notes="On second thought."),
        ]
    )
    scripts.append(script)

    curated(client, signac)

    assert refused(script.answers[1])
    work = details(client, signac)
    assert (work["style"], work["curators_notes"]) == (
        "Impressionism",
        "Light and colour.",
    )


@pytest.mark.parametrize(
    ("before", "choices"),
    [
        ({}, chosen(["details", "tags"], again=True)),
        ({"style": "Cubism"}, chosen(["style"], again=True)),
        ({"style": "Cubism"}, chosen(["style"], again=False)),
    ],
    ids=["not asked for", "the user's", "not missing"],
)
def test_nothing_is_refused_when_the_style_stays_as_it_is(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    before: dict[str, str],
    choices: Choices,
) -> None:
    if before:
        edit(client, signac, before)
    script = Script([without_style(signac)])
    scripts.append(script)

    curated(client, signac, choices)

    assert "saved" in script.answers[0]
    assert details(client, signac)["style"] == before.get("style")


def test_nothing_is_refused_when_the_user_cleared_the_style(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    edit(client, signac, {"style": "Cubism"})
    edit(client, signac, {"style": None})
    script = Script([without_style(signac)])
    scripts.append(script)

    curated(client, signac)

    assert "saved" in script.answers[0]


def test_nothing_is_refused_when_the_work_keeps_the_style_of_an_earlier_run(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = Script([without_style(signac)])
    scripts.extend([Script([saving(signac, style="Impressionism")]), script])
    curated(client, signac)

    curated(client, signac)

    assert "saved" in script.answers[0]
    assert details(client, signac)["style"] == "Impressionism"


def test_nothing_is_refused_when_the_curator_may_use_no_styles(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    for style in lists(client)["styles"]:
        change(client, "styles", name=style["name"], curator_may_use=False)
    script = Script([without_style(signac)])
    scripts.append(script)

    curated(client, signac)

    assert "saved" in script.answers[0]


def test_each_work_of_a_task_is_refused_once(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    """A task can hold a few works by one artist, which the trial tries out."""
    other = artwork_id(client, "Die Welle.jpg")
    script = Script([without_style(one) for one in (signac, other, signac, other)])
    scripts.append(script)
    curator = client.app.state.curator  # type: ignore[attr-defined]
    saved: Saved = {}
    task = curating_task(
        (signac, other), saved, lists=curator.library.catalog.lists.lists()
    )

    client.portal.call(curator.run, task)  # type: ignore[attr-defined]

    assert [refused(answer) for answer in script.answers] == [True, True, False, False]
    assert set(saved) == {signac, other}
