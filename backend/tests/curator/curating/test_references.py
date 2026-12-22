"""A reference that the Curator gives with other words around it, such as the title of
the result."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.curator.store import ModelStore
from support.curating import (
    CHOSEN,
    LA_ROCHELLE_PICTURE,
    curated,
    details,
    found,
    saving,
    searching,
)
from support.curator_runs import seeing
from support.fake_source import Answer, Museum
from support.paintings import as_file, brushwork
from support.scripted_model import Calls, Script, Turn

SEARCH = searching("Signac La Rochelle")
NOT_FOUND = "There is no result with this reference in this task."


def saving_as(artwork: str, reference: Callable[[Script], str], **more: Any) -> Turn:
    """A turn that saves a match with what this makes of the references."""

    def calls(script: Script) -> Calls:
        given = {"id": artwork, "verdict": "the same work", "notes": "Found it."}
        return [
            ("save_details", {**given, "result": reference(script), **CHOSEN, **more})
        ]

    return calls


@pytest.mark.parametrize(
    "written",
    [
        "{} — Tableau I (1921)",
        "“La Rochelle” [{}]",
        "reference:_{}_",
        "{0}, which is {0}",
        "The harbour in small dots of colour. " * 8 + "{}",
    ],
    ids=["a title", "brackets", "glued signs", "twice", "long"],
)
def test_a_reference_with_other_text_around_it_is_accepted(
    client: TestClient, scripts: list[Script], signac: str, written: str
) -> None:
    script = Script(
        [SEARCH, saving_as(signac, lambda script: written.format(found(script)))]
    )
    scripts.append(script)

    curated(client, signac)

    assert "saved" in script.answers[1]
    assert details(client, signac)["title"] == "La Rochelle"


@pytest.mark.parametrize(
    "written",
    [
        lambda script: "La Rochelle (1912)",
        lambda script: f"{found(script, 0)} or {found(script, 1)}",
        lambda script: f"x{found(script)}",
        lambda script: f"{found(script)}7",
        lambda script: found(script)[:-1],
    ],
    ids=["none", "two", "in a word", "with more", "cut off"],
)
def test_text_without_exactly_one_reference_is_refused(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    written: Callable[[Script], str],
) -> None:
    script = Script([SEARCH, saving_as(signac, written)])
    scripts.append(script)

    curated(client, signac)

    assert script.answers[1]["problem"].startswith(NOT_FOUND)


def with_title(script: Script, number: int = 0) -> str:
    """Return the reference of a result as models write it."""
    return f"{found(script, number)} — La Rochelle (1912)"


def test_every_reference_of_a_save_can_have_text_around_it(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    def all_of_them(script: Script) -> Calls:
        turn = saving_as(
            signac,
            with_title,
            description="A harbour in dots. Boats lie at the quay.",
            description_from=with_title(script),
            style="Neo-Impressionism",
            style_from=with_title(script),
        )
        assert callable(turn)
        return turn(script)

    scripts.append(Script([SEARCH, all_of_them]))

    curated(client, signac)

    origins = details(client, signac)["origins"]
    assert origins["style"]["name"] == "Museum 1"
    assert origins["description"]["name"] == "Museum 1"


def test_a_considered_result_can_have_text_around_its_reference(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    def considering(script: Script) -> Calls:
        one = {"result": with_title(script, 1), "why": "Seen from the sea"}
        turn = saving(signac)
        assert callable(turn)
        [(tool, given)] = turn(script)
        return [(tool, {**given, "considered": [one]})]

    scripts.append(Script([SEARCH, considering]))

    curated(client, signac)

    [considered] = details(client, signac)["curator_candidates"]
    assert considered["title"] == "Entrance to the Port of La Rochelle"


def test_a_picture_can_be_looked_at_with_text_around_its_reference(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum
) -> None:
    seeing(ModelStore(client.app.state.settings.data_dir))  # type: ignore[attr-defined]
    museum.answers[LA_ROCHELLE_PICTURE] = Answer(as_file(brushwork(1)))

    def looking(script: Script) -> Calls:
        return [("look_at_found_picture", {"reference": with_title(script)})]

    script = Script([SEARCH, looking, saving(signac)])
    scripts.append(script)

    curated(client, signac)

    assert script.answers[1] == {"picture": "La Rochelle", "source": "Museum 1"}
