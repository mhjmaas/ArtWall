"""What the Curator hears beside the facts of a tool while it curates a work: advice for
each situation, and how close the pictures are to that of the work."""

from __future__ import annotations

from pathlib import Path
from typing import Any, get_args

import pytest
from fastapi.testclient import TestClient

from artwall.curator.curating.advice import ADVICE
from artwall.curator.situations import Situation
from support.by_artist import RIGHT_TITLE, listing
from support.curating import curated, saving, searching
from support.curator_runs import artwork_id
from support.scripted_model import Script


@pytest.mark.usefixtures("nothing_to_go_by")
def test_curating_gets_its_advice_with_the_facts(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    script = Script([listing(), saving()])
    scripts.append(script)

    curated(client, winter)

    assert script.answers[0]["next"] == ADVICE["recognized"]


def test_curating_has_advice_for_every_situation() -> None:
    assert ADVICE.keys() == {*get_args(Situation)}


@pytest.mark.usefixtures("nothing_to_go_by")
def test_pictures_are_compared_with_the_work_of_the_task_by_itself(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    script = Script([searching(RIGHT_TITLE), listing(), saving()])
    scripts.append(script)

    curated(client, winter)

    found, works, _ = script.answers
    results = found["sources"][0]["results"]
    assert [one["title"] for one in results if "same_picture" in one] == [RIGHT_TITLE]
    # It was recognized before, so the list goes on past it.
    assert works["pictures"]["compared"] == 20


def test_a_search_does_without_a_picture_that_cannot_be_read(
    client: TestClient, scripts: list[Script], art_root: Path
) -> None:
    plain = artwork_id(client, "Plain.jpg")
    (art_root / "By Artist" / "Plain.jpg").write_bytes(b"no picture")
    named: list[tuple[str, dict[str, Any]]] = [
        ("search_sources", {"words": RIGHT_TITLE, "like": plain})
    ]
    script = Script([searching(RIGHT_TITLE), named, saving()])
    scripts.append(script)

    curated(client, plain)

    by_itself, given, _ = script.answers
    results = by_itself["sources"][0]["results"]
    assert RIGHT_TITLE in [one["title"] for one in results]
    assert not any("closeness" in one for one in results)
    assert given == {"problem": "The picture could not be read."}
