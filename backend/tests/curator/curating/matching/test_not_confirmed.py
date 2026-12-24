"""A match that no picture confirmed: it is kept with its details, and the work and its
notes say so, whatever the model wrote."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.choices import Choices, chosen
from artwall.core.config import Settings
from artwall.curator.store import ModelStore
from support.curating import (
    LA_ROCHELLE,
    LA_ROCHELLE_PICTURE,
    curated,
    details,
    edit,
    looking_at,
    saving,
    searching,
)
from support.curator_runs import seeing
from support.evidence import evidence_of
from support.fake_source import Answer, Museum
from support.paintings import as_file, brushwork
from support.scripted_model import Calls, Script, Turn

SEARCH = searching("La Rochelle")
NO_PICTURE = "Match not confirmed: Museum 1 gave no picture to compare."
NOT_RECOGNIZED = (
    "Match not confirmed: Artwall did not recognize your work in the picture from"
    " Museum 1, and the Curator did not look at both pictures."
)
NOT_COMPARED = (
    "Match not confirmed: Artwall did not compare your work with the picture from"
    " Museum 1, and the Curator did not look at both pictures."
)
ONLY_THE_CURATOR = (
    "Match not confirmed: Artwall did not recognize your work in the picture from"
    " Museum 1. The Curator looked at both pictures and found it the same."
)
ONLY_THE_CURATOR_COMPARED = (
    "Match not confirmed: Artwall did not compare your work with the picture from"
    " Museum 1. The Curator looked at both pictures and found it the same."
)
OTHERS_STAY = (
    "A picture confirmed this match, but not the details that stay from an earlier one."
)
STILL = "The match from before stays, and is still not confirmed."
WITHOUT_PICTURE = {**LA_ROCHELLE, "id": 3, "image_id": None}


@pytest.fixture
def art_root(art_root: Path) -> Path:
    """The art root, with a picture that can be recognized."""
    path = art_root / "By Artist" / "Signac" / "Paul Signac - La Rochelle.jpg"
    brushwork(1).save(path)
    return art_root


@pytest.fixture(autouse=True)
def picture(museum: Museum) -> None:
    """The museum has the picture of the user's work."""
    museum.answers[LA_ROCHELLE_PICTURE] = Answer(as_file(brushwork(1)))


@pytest.fixture
def sees_pictures(client: TestClient, settings: Settings) -> None:
    """The model gets pictures, so it can look at them."""
    seeing(ModelStore(settings.data_dir))


def comparing(artwork: str) -> Turn:
    """A turn that searches, and has Artwall compare the pictures."""
    return [("search_sources", {"words": "La Rochelle", "like": artwork})]


def matching(number: int = 0, **more: Any) -> Turn:
    return saving(verdict="the same work", result=number, notes="Found it.", **more)


def run(client: TestClient, scripts: list[Script], work: str, *turns: Turn) -> Script:
    script = Script(list(turns))
    scripts.append(script)
    curated(client, work)
    return script


def test_a_match_without_a_picture_is_kept_and_marked(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum
) -> None:
    museum.answers["/search"] = {"data": [WITHOUT_PICTURE]}

    run(client, scripts, signac, SEARCH, matching())

    work = details(client, signac)
    assert (work["title"], work["artist"], work["year"]) == (
        "La Rochelle",
        "Paul Signac",
        1912,
    )
    assert work["curation_status"] == "curated"
    assert work["match_not_confirmed"] is True
    assert work["curators_notes"] == f"Found it. {NO_PICTURE}"


@pytest.fixture
def no_time_to_compare(monkeypatch: pytest.MonkeyPatch) -> None:
    """Artwall searches, but has no time to compare a picture."""
    monkeypatch.setattr("artwall.curator.tools.compared.SEARCH_SECONDS", 0.0)
    monkeypatch.setattr("artwall.curator.tools.artist_works.COMPARE_SECONDS", 0.0)


@pytest.mark.usefixtures("no_time_to_compare")
def test_a_match_whose_picture_nobody_compared_says_that_instead(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    run(client, scripts, signac, SEARCH, matching())

    work = details(client, signac)
    assert work["match_not_confirmed"] is True
    assert work["curators_notes"] == f"Found it. {NOT_COMPARED}"


def test_a_match_that_artwall_did_not_recognize_says_that_it_compared(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum
) -> None:
    museum.answers[LA_ROCHELLE_PICTURE] = Answer(as_file(brushwork(2)))

    run(client, scripts, signac, comparing(signac), matching())

    work = details(client, signac)
    assert work["match_not_confirmed"] is True
    assert work["curators_notes"] == f"Found it. {NOT_RECOGNIZED}"


def test_a_match_that_artwall_recognized_is_confirmed_without_a_look(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    run(client, scripts, signac, comparing(signac), matching())

    work = details(client, signac)
    assert work["match_not_confirmed"] is False
    assert work["curators_notes"] == "Found it."


@pytest.mark.usefixtures("sees_pictures")
@pytest.mark.parametrize("saved", [0, 2], ids=["the same result", "found again"])
def test_a_look_of_the_curator_alone_does_not_confirm_a_match(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum, saved: int
) -> None:
    """Another search gives the same result another reference."""
    museum.answers[LA_ROCHELLE_PICTURE] = Answer(as_file(brushwork(2)))

    turns = [comparing(signac), SEARCH, looking_at(signac), matching(saved)]
    run(client, scripts, signac, *turns)

    work = details(client, signac)
    assert (work["title"], work["year"]) == ("La Rochelle", 1912)
    assert work["curation_status"] == "curated"
    assert work["match_not_confirmed"] is True
    assert work["curators_notes"] == f"Found it. {ONLY_THE_CURATOR}"


@pytest.mark.usefixtures("sees_pictures")
@pytest.mark.parametrize("before", [False, True], ids=["never", "only its print"])
def test_the_notes_do_not_say_that_artwall_compared_when_there_was_no_time(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    before: bool,
) -> None:
    """A print that was kept tells how close a picture is, but not whether it is the
    same work."""
    if before:
        run(client, scripts, signac, comparing(signac), matching())
        for path in settings.data_dir.glob("source-answers/*.details"):
            path.unlink()
    monkeypatch.setattr("artwall.curator.tools.compared.SEARCH_SECONDS", 0.0)

    turns = [comparing(signac), looking_at(signac), matching()]
    script = run(client, scripts, signac, *turns)

    [found_first, *_] = script.answers[0]["sources"][0]["results"]
    assert ("closeness" in found_first) is before
    work = details(client, signac)
    assert work["match_not_confirmed"] is True
    assert work["curators_notes"] == f"Found it. {ONLY_THE_CURATOR_COMPARED}"


@pytest.mark.usefixtures("no_time_to_compare")
def test_that_a_match_is_not_confirmed_is_never_cut_off(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    long = {"notes": "The museum lists it. " * 40}
    reason = {"style": None, "why_no_style": "None of them fits at all. " * 10}

    save = saving(verdict="the same work", result=0, **long, **reason)
    run(client, scripts, signac, SEARCH, save)

    notes = details(client, signac)["curators_notes"]
    assert len(notes) <= 600
    assert notes.startswith("The museum lists it. ")
    assert f"{NOT_COMPARED} No style: None" in notes


def test_a_later_run_confirms_the_match(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum
) -> None:
    rochelle = museum.answers.pop(LA_ROCHELLE_PICTURE)
    run(client, scripts, signac, SEARCH, matching())
    assert details(client, signac)["match_not_confirmed"] is True
    museum.answers[LA_ROCHELLE_PICTURE] = rochelle

    run(client, scripts, signac, comparing(signac), matching())

    work = details(client, signac)
    assert work["match_not_confirmed"] is False
    assert work["curators_notes"] == "Found it."


@pytest.mark.parametrize("parts", [["details"], ["style", "tags"]])
def test_a_later_run_that_keeps_the_match_says_that_it_is_still_not_confirmed(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    museum: Museum,
    parts: list[Any],
) -> None:
    # So that Artwall recognizes nothing before the Curator gives the work up.
    museum.answers[LA_ROCHELLE_PICTURE] = Answer(as_file(brushwork(2)))
    run(client, scripts, signac, SEARCH, matching())
    scripts.append(Script([saving(notes="Nothing new.")]))

    curated(client, signac, Choices(frozenset(parts), frozenset(parts)))

    work = details(client, signac)
    assert (work["title"], work["match_not_confirmed"]) == ("La Rochelle", True)
    assert work["curators_notes"] == f"Nothing new. {STILL}"


def test_it_is_asked_once_to_save_the_result_that_artwall_recognized(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum
) -> None:
    museum.answers["/search"] = {"data": [WITHOUT_PICTURE, LA_ROCHELLE]}
    bare = _by_picture(has_picture=False)

    script = run(client, scripts, signac, comparing(signac), bare, bare)

    asked, kept = script.answers[1:]
    [recognized] = [one["reference"] for one in evidence_of(script)["recognized"]]
    assert "Artwall recognized the user's work" in asked["problem"]
    assert recognized in asked["problem"]
    assert [one["reference"] for one in asked["recognized"]] == [recognized]
    assert "saved" in kept
    work = details(client, signac)
    assert work["match_not_confirmed"] is True
    assert work["curators_notes"] == f"Found it. {NO_PICTURE}"


def test_saving_the_recognized_result_after_that_confirms_the_match(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum
) -> None:
    museum.answers["/search"] = {"data": [WITHOUT_PICTURE, LA_ROCHELLE]}

    run(
        client,
        scripts,
        signac,
        comparing(signac),
        _by_picture(has_picture=False),
        _by_picture(has_picture=True),
    )

    work = details(client, signac)
    assert work["match_not_confirmed"] is False
    assert work["origins"]["title"]["link"] == "https://museum.example/works/1"


def test_giving_the_work_up_after_that_is_asked_about_as_well(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum
) -> None:
    """Each question once, however the model changes its mind."""
    museum.answers["/search"] = {"data": [WITHOUT_PICTURE, LA_ROCHELLE]}
    bare = _by_picture(has_picture=False)
    give_up = saving(notes="Not sure.")

    script = run(
        client, scripts, signac, comparing(signac), bare, give_up, bare, give_up
    )

    first, second, third, fourth = script.answers[1:]
    assert "no picture confirms the result that you gave" in first["problem"]
    assert "so there is a match" in second["problem"]
    assert "saved" in third
    assert "saved" in fourth
    assert details(client, signac)["curation_status"] == "unable-to-match"


def test_the_notes_tell_when_details_stay_that_the_match_does_not_confirm(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum
) -> None:
    museum.answers["/search"] = {"data": [{**WITHOUT_PICTURE, "date_start": 1929}]}
    run(client, scripts, signac, SEARCH, matching())
    museum.answers["/search"] = {"data": [LA_ROCHELLE]}
    comparing_again: Turn = [("search_sources", {"words": "Signac", "like": signac})]
    save = matching(style=None, tags=None)
    scripts.append(Script([comparing_again, save]))

    curated(client, signac, chosen(["details"], again=False))

    work = details(client, signac)
    assert (work["year"], work["match_not_confirmed"]) == (1929, True)
    assert work["curators_notes"] == f"Found it. {OTHERS_STAY}"


def test_a_recognized_picture_by_another_artist_is_no_reason_to_ask(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum
) -> None:
    """It can be a copy."""
    copy = {**LA_ROCHELLE, "artist_title": "Robert Havell"}
    museum.answers["/search"] = {"data": [WITHOUT_PICTURE, copy]}
    edit(client, signac, {"title": "La Rochelle", "artist": "Paul Signac"})

    bare = _by_picture(has_picture=False)
    script = run(client, scripts, signac, comparing(signac), bare)

    assert "saved" in script.answers[1]


def _place(script: Script, *, has_picture: bool) -> int:
    """Return the number of the result with or without a picture, because the closest
    comes first."""
    results = script.answers[0]["sources"][0]["results"]
    [number] = [
        index
        for index, one in enumerate(results)
        if bool(one.get("same_picture")) is has_picture
    ]
    return number


def _by_picture(*, has_picture: bool) -> Turn:
    """A turn that saves the result with the picture that Artwall recognized, or the
    one without a picture."""

    def calls(script: Script) -> Calls:
        turn = matching(_place(script, has_picture=has_picture))
        assert callable(turn)
        return turn(script)

    return calls
