"""The Curator says "no clear match" for a work whose picture Artwall recognized: it is
asked once to look again, and the notes tell when they still disagree."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.core.codes import ToldCode, told
from artwall.curator import workbench
from artwall.curator.model.store import ModelStore
from support.asking_again import DOWN, SNOW, STILL_SILENT, then, told_again
from support.by_artist import (
    ARTIST,
    RIGHT,
    RIGHT_TITLE,
    SEARCHED_TITLE,
    listed,
    listing,
    looking,
    saving_listed,
    searching_like,
)
from support.client import rescan
from support.curating import both_notes, curated, details, saving, searching
from support.curator_runs import artwork_id
from support.fake_source import Answer, InTurns, Museum
from support.fake_wikidata import Wikidata
from support.file_name_requests import switch
from support.giving_up import refused_for_the_picture, without_pictures
from support.paintings import brushwork
from support.scripted_model import Script, Turn
from support.title_search import hang

pytestmark = pytest.mark.usefixtures("nothing_to_go_by")

WITHOUT_ANY: dict[str, Any] = {"style": None, "tags": None}


def test_a_recognized_picture_is_not_overruled_without_a_second_thought(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    script = Script([listing(like=winter), saving(), looking(winter), saving_listed()])
    scripts.append(script)

    assert curated(client, winter)["result"] == "curated"

    refused = script.answers[1]
    assert refused_for_the_picture(refused)
    assert listed(script) in refused["problem"]
    assert "often a crop of the whole work" in refused["problem"]
    # The evidence can have shown them already.
    assert "Look at both pictures" not in refused["problem"]
    assert "Compare the pictures once more" in refused["problem"]
    assert refused["recognized"] == [
        {
            "reference": listed(script),
            "source": "Wikidata",
            "title": RIGHT_TITLE,
            "artist": ARTIST,
            "year": 1878,
        }
    ]
    assert details(client, winter)["title"] == RIGHT_TITLE


@pytest.mark.parametrize(
    ("why", "said"),
    [
        (
            "Other trees",
            told("curator-disagrees", source="Wikidata", why="Other trees"),
        ),
        (None, told("curator-disagrees-without-reason", source="Wikidata")),
        (" ", told("curator-disagrees-without-reason", source="Wikidata")),
    ],
)
def test_a_second_no_is_kept_and_the_notes_tell_why(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    why: str | None,
    said: ToldCode,
) -> None:
    """A reason with the first save is no second thought."""
    saves = [saving(why_not_the_same=why)] * 2
    script = Script([listing(like=winter), *saves])
    scripts.append(script)

    assert curated(client, winter)["result"] == "unable-to-match"

    first, second = script.answers[1:]
    assert refused_for_the_picture(first)
    assert "saved" in second
    assert both_notes(client, winter) == ("Nothing clear.", [said])


def test_a_model_without_pictures_is_told_to_save_it(
    client: TestClient, scripts: list[Script], winter: str, model: ModelStore
) -> None:
    without_pictures(model)
    script = Script([listing(like=winter), saving(), saving_listed()])
    scripts.append(script)

    curated(client, winter)

    assert refused_for_the_picture(script.answers[1])
    assert "both pictures" not in script.answers[1]["problem"]
    assert details(client, winter)["title"] == RIGHT_TITLE


def test_a_recognized_picture_by_another_artist_can_be_a_copy(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    hang(wikidata, 1, SEARCHED_TITLE, RIGHT)
    script = Script([searching_like(winter), saving()])
    scripts.append(script)

    curated(client, winter)

    assert script.answers[0]["sources"][0]["results"][0]["same_picture"] is True
    assert list(script.answers[1]) == ["saved"]
    assert details(client, winter)["curators_notes"] == "Nothing clear."


def test_a_missing_style_and_a_recognized_picture_are_asked_about_at_once(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    script = Script([listing(like=winter), *[saving(**WITHOUT_ANY, notes="No.")] * 2])
    scripts.append(script)

    curated(client, winter)

    first, second = script.answers[1:]
    assert refused_for_the_picture(first)
    assert "no style" in first["problem"]
    assert "tags that fit" in first["problem"]
    assert "everything else the same" not in first["problem"]
    assert "saved" in second


def test_a_work_that_a_silent_source_has_is_refused_at_once_with_what_it_found(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    museum_only.answers["/search"] = InTurns([DOWN, Answer({"data": [SNOW]})])
    script = Script([searching_like(winter), saving(), saving()])
    scripts.append(script)

    curated(client, winter)

    first, second = script.answers[1:]
    assert refused_for_the_picture(first)
    [again] = told_again(script)["found"]
    [result] = again["sources"][0]["results"]
    assert first["recognized"][0]["reference"] == result["reference"]
    assert "What you saved" not in str(first)
    assert "leave it at what you saved" not in str(first)
    assert list(second) == ["saved"]


def test_long_reasons_are_shortened_and_take_no_room_of_the_notes(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    notes = ("Looked at it. " * 42).strip()
    long = "Every tree stands in another place than in the picture. " * 9
    given = {
        "style": None,
        "why_no_style": long,
        "why_not_the_same": long,
        "notes": notes,
    }
    save: Turn = saving(**given)
    museum_only.answers["/search"] = InTurns([Answer({"data": [SNOW]}), DOWN])
    scripts.append(
        Script([searching_like(winter, "Snow"), searching("Sisley"), save, save])
    )

    curated(client, winter)

    why = ("Every tree stands in another place than in the picture. " * 3).strip()
    assert len(why) <= 200
    assert both_notes(client, winter) == (
        notes,
        [
            told("curator-disagrees", source="Museum", why=why),
            STILL_SILENT,
            told("no-style-fits", why=why),
        ],
    )


@pytest.mark.parametrize("sees", [True, False], ids=["sees pictures", "sees none"])
def test_an_artist_that_was_read_wrongly_from_the_file_changes_nothing(
    client: TestClient,
    scripts: list[Script],
    art_root: Path,
    model: ModelStore,
    sees: bool,
) -> None:
    """The title stands before the artist, so that is taken for the artist."""
    file = art_root / "Seascapes" / f"{SEARCHED_TITLE} - {ARTIST}.jpg"
    brushwork(RIGHT).resize((800, 600)).save(file)
    rescan(client)
    switch(client, True)
    artwork = artwork_id(client, file.name)
    assert details(client, artwork)["artist"] == SEARCHED_TITLE
    if not sees:
        without_pictures(model)
    looks = [looking(artwork)] if sees else []
    script = Script([listing(like=artwork), saving(), *looks, saving_listed()])
    scripts.append(script)

    assert curated(client, artwork)["result"] == "curated"

    assert refused_for_the_picture(script.answers[1])
    after = details(client, artwork)
    assert (after["title"], after["artist"]) == (RIGHT_TITLE, ARTIST)


@pytest.mark.parametrize("ends", ["SECONDS_TO_DECIDE", "REQUESTS_TO_DECIDE"])
def test_near_the_end_of_the_task_nothing_is_refused(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    monkeypatch: pytest.MonkeyPatch,
    ends: str,
) -> None:
    """A task that reaches a limit saves nothing at all."""

    def end_comes_near() -> None:
        monkeypatch.setattr(workbench, ends, 10_000)

    script = Script([listing(like=winter), then(end_comes_near, saving(**WITHOUT_ANY))])
    scripts.append(script)

    curated(client, winter)

    assert "saved" in script.answers[1]
    assert details(client, winter)["artwalls_notes"] == [
        told("curator-disagrees-without-reason", source="Wikidata")
    ]
