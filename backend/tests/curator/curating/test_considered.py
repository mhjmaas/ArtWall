"""The results that the Curator considered without a match, and the plain texts in which
it gives them, also from a program."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.curator.model.store import ModelStore
from artwall.curator.model.trial import Line, TrialResult
from support.curating import CHOSEN, curated, details, found, saving, searching
from support.scripted_model import Calls, Script, Turn

SEARCH = searching("Signac La Rochelle")
FORM = "Give each as “reference: why it is another work”."


def considering(*texts: str) -> Turn:
    """A turn that gives up, with these as the results that it considered. “{0}” stands
    for the reference of the first that was found, and so on."""

    def calls(script: Script) -> Calls:
        references = [found(script, 0), found(script, 1)]
        considered = [text.format(*references) for text in texts]
        given = {"verdict": "no clear match", "notes": "Nothing clear.", **CHOSEN}
        return [("save_details", {**given, "considered": considered})]

    return calls


def considered_by(
    client: TestClient, scripts: list[Script], work: str, *texts: str
) -> tuple[dict[str, Any], list[tuple[str, str]]]:
    """Save with these, and return the answer with the title and reason of each that was
    kept."""
    script = Script([SEARCH, considering(*texts)])
    scripts.append(script)
    curated(client, work)
    assert script.retries == []
    kept = details(client, work)["curator_candidates"]
    return script.answers[1], [(one["title"], one["why"]) for one in kept]


def programs(client: TestClient) -> None:
    """Have the model's test say that it writes programs."""
    lines = tuple(Line(one, passed=True) for one in ("answers", "tools", "steps"))
    store = ModelStore(client.app.state.settings.data_dir)  # type: ignore[attr-defined]
    store.change(lambda one: replace(one, test=TrialResult(lines)))


@pytest.mark.parametrize(
    ("text", "why"),
    [
        ("{0}: Other boats", "Other boats"),
        ("{0} — La Rochelle: Other boats", "La Rochelle: Other boats"),
        ("{0}: The same place as in {1}", None),
        ("La Rochelle ({0}): Other boats", "Other boats"),
        ("{0}", ""),
    ],
    ids=["as told", "with its title", "naming another", "title first", "no reason"],
)
def test_a_result_is_read_from_its_reference_with_the_reason(
    client: TestClient, scripts: list[Script], signac: str, text: str, why: str | None
) -> None:
    answer, [(title, told)] = considered_by(client, scripts, signac, text)

    assert "changed" not in answer
    assert title == "La Rochelle"
    if why is None:
        assert told.startswith("The same place as in ")
    else:
        assert told == why


def test_one_that_cannot_be_read_is_left_out_and_the_rest_is_kept(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    texts = ("La Rochelle: Other boats", "{1}: Seen from the sea", "")

    answer, kept = considered_by(client, scripts, signac, *texts)

    assert "saved" in answer
    assert answer["changed"] == [
        "2 of the results that you considered name no reference of this task, so"
        f" Artwall left them out. {FORM}"
    ]
    assert kept == [("Entrance to the Port of La Rochelle", "Seen from the sea")]


def test_no_more_than_ten_are_kept(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    answer, kept = considered_by(client, scripts, signac, *["{0}: Other boats"] * 12)

    assert answer["changed"] == [
        "Artwall read only the first 10 of your considered results."
    ]
    assert len(kept) == 10


def test_with_a_match_they_do_not_count(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    match = {"verdict": "the same work", "result": 0}
    script = Script([SEARCH, saving(**match, considered=[(1, "Another")])])
    scripts.append(script)

    curated(client, signac)

    assert "changed" not in script.answers[1]
    assert details(client, signac)["curator_candidates"] == []


def test_a_program_gives_them_as_plain_texts_too(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    """In Code Mode, a program cannot make an object, so no input may need one."""
    programs(client)
    program = """
import asyncio
found = await search_sources(words='Signac La Rochelle')
first, second = found['sources'][0]['results']
await save_details(
    verdict='no clear match',
    notes='Nothing clear.',
    style='Impressionism',
    tags=['harbour', 'Dots'],
    new_tags=['Dots: Painted in small dots.'],
    considered=[f"{one['reference']}: Other boats" for one in (first, second)],
)
"""
    script = Script([program])
    scripts.append(script)

    curated(client, signac)

    assert script.offered[0] == ["run_code"]
    assert "“Dots” is not in the tags" in str(script.answers[0]["changed"])
    work = details(client, signac)
    assert [one["why"] for one in work["curator_candidates"]] == ["Other boats"] * 2
    assert work["tags"] == ["harbour"]
    suggested = client.get("/api/lists/proposal").json()["suggestions"]["tags"]
    assert [one["name"] for one in suggested] == ["Dots"]


@pytest.mark.parametrize("in_a_program", [False, True], ids=["a call", "a program"])
def test_one_text_does_for_a_list_of_one(
    client: TestClient, scripts: list[Script], signac: str, in_a_program: bool
) -> None:
    given = {
        "verdict": "no clear match",
        "notes": "Nothing clear.",
        "style": "Impressionism",
        "tags": "harbour",
        "new_tags": "Dots: Painted in small dots.",
    }
    save: Turn = [("save_details", given)]
    if in_a_program:
        programs(client)
        inputs = ", ".join(f"{name}={value!r}" for name, value in given.items())
        save = f"await save_details({inputs})"
    script = Script([save])
    scripts.append(script)

    curated(client, signac)

    assert script.retries == []
    assert details(client, signac)["tags"] == ["harbour"]
    suggested = client.get("/api/lists/proposal").json()["suggestions"]["tags"]
    assert [one["name"] for one in suggested] == ["Dots"]


def test_an_input_that_does_not_exist_is_told(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    """A misspelled one would be lost without a word. The ID of the work is no loss."""
    script = Script([saving(id=signac, tag="harbour", colour="blue")])
    scripts.append(script)

    curated(client, signac)

    [answer] = script.answers
    assert "saved" in answer
    assert answer["changed"] == [
        "save_details has no input “tag” and “colour”, so Artwall left that out."
    ]
