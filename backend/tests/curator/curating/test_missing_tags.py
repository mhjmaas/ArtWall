"""A work that would end up without tags that say something about it: the save is
kept, and the Curator is asked once for the tags that fit."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.choices import chosen
from support.curating import curated, details, edit, saving
from support.curator_runs import artwork_id
from support.list_requests import change, lists
from support.scripted_model import Script, Turn

KEPT = "Kept. The details are saved once you are done."


def without_tags(artwork: str, **details: Any) -> Turn:
    """A turn that saves a work without tags."""
    return saving(artwork, **{"tags": None, **details})


def asks_for_tags(answer: dict[str, Any]) -> bool:
    assert answer["saved"] == KEPT
    return "tags_missing" in answer


@pytest.fixture
def art_root(art_root: Path) -> Path:
    """The art root, with a tag in the file of Die Welle that says nothing about it."""
    (art_root / "Seascapes" / "Die Welle.json").write_text(
        json.dumps({"tags": ["archive"]})
    )
    return art_root


@pytest.fixture
def tagged_in_file(client: TestClient) -> str:
    """The ID of Die Welle."""
    return artwork_id(client, "Die Welle.jpg")


def test_a_save_without_tags_is_kept_and_asks_once_for_those_that_fit(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = Script([without_tags(signac), without_tags(signac, notes="None fit.")])
    scripts.append(script)

    curated(client, signac)

    first, second = script.answers
    assert asks_for_tags(first)
    assert "with everything else the same" in first["tags_missing"]
    assert not asks_for_tags(second)
    work = details(client, signac)
    assert work["tags"] == []
    assert work["curators_notes"].startswith("None fit.")


def test_ending_the_task_without_tags_saves_the_work_as_it_is(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = Script([without_tags(signac, style="Impressionism")])
    scripts.append(script)

    curated(client, signac)

    # What it was answered came with the request after it.
    assert asks_for_tags(script.answers[0])
    assert details(client, signac)["style"] == "Impressionism"


def test_saving_again_with_tags_keeps_those(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = Script([without_tags(signac), saving(signac, tags=["harbour", "boats"])])
    scripts.append(script)

    curated(client, signac)

    assert not asks_for_tags(script.answers[1])
    assert details(client, signac)["tags"] == ["harbour", "boats"]


def test_tags_from_the_file_do_not_count(
    client: TestClient, scripts: list[Script], tagged_in_file: str
) -> None:
    script = Script([without_tags(tagged_in_file)])
    scripts.append(script)

    curated(client, tagged_in_file)

    assert asks_for_tags(script.answers[0])
    assert details(client, tagged_in_file)["tags"] == ["archive"]


def test_a_tag_from_the_file_that_the_curator_chose_counts(
    client: TestClient, scripts: list[Script], tagged_in_file: str
) -> None:
    change(client, "tags", name="archive", curator_may_use=True)
    script = Script([saving(tagged_in_file, tags=["archive"])])
    scripts.append(script)

    curated(client, tagged_in_file)

    assert not asks_for_tags(script.answers[0])


def test_a_tag_that_the_user_took_off_does_not_count(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    edit(client, signac, {"tags": ["harbour"]})
    edit(client, signac, {"tags": []})
    script = Script([saving(signac, tags=["harbour"])])
    scripts.append(script)

    curated(client, signac)

    assert asks_for_tags(script.answers[0])
    assert details(client, signac)["tags"] == []


def test_it_asks_for_nothing_when_the_work_has_a_tag_of_the_user(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    edit(client, signac, {"tags": ["harbour"]})
    script = Script([without_tags(signac)])
    scripts.append(script)

    curated(client, signac)

    assert not asks_for_tags(script.answers[0])


def test_it_asks_for_nothing_when_the_work_keeps_the_tags_of_an_earlier_run(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = Script([without_tags(signac)])
    scripts.extend([Script([saving(signac, tags=["harbour"])]), script])
    curated(client, signac)

    curated(client, signac)

    assert not asks_for_tags(script.answers[0])
    assert details(client, signac)["tags"] == ["harbour"]


def test_it_asks_for_nothing_when_tags_were_not_asked_for(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = Script([without_tags(signac)])
    scripts.append(script)

    curated(client, signac, chosen(["details", "style"], again=True))

    assert not asks_for_tags(script.answers[0])


def test_it_asks_for_nothing_when_the_curator_may_use_no_tags(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    for tag in lists(client)["tags"]:
        change(client, "tags", name=tag["name"], curator_may_use=False)
    script = Script([without_tags(signac)])
    scripts.append(script)

    curated(client, signac)

    assert not asks_for_tags(script.answers[0])


def test_a_save_without_a_style_and_tags_is_asked_for_both_at_once(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = Script([without_tags(signac, style=None, why_no_style=None)])
    scripts.append(script)

    curated(client, signac)

    problem = script.answers[0]["problem"]
    assert "This work would have no style." in problem
    assert "Choose the tags that fit as well." in problem
