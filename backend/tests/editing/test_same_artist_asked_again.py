"""A yes to a question that is another one by the time that it is saved. Two artists who
became one cannot be taken apart again, so then nothing is saved."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from httpx import Response

from artwall.core.codes import told
from support.artist_names import (
    artists,
    from_museum,
    match_artist,
    stored_names,
    told_by_wikidata,
)
from support.client import rescan
from support.edit_requests import BLUE_RAY, SUNSET, detail, save
from support.files import make_image
from support.same_artist import (
    REMBRANDT,
    RIJN,
    WAVE,
    ask,
    ask_about,
    hang_five_works,
    save_answer,
    say_yes,
    two_rembrandts,
    yes_to,
)
from support.told_codes import refused_fields


@pytest.fixture(autouse=True)
def five_works(client: TestClient, art_root: Path) -> None:
    hang_five_works(client, art_root)


@pytest.fixture
def rembrandts(client: TestClient) -> TestClient:
    two_rembrandts(client)
    return client


def _changed(response: Response) -> bool:
    return refused_fields(response) == {"artist": told("same-artist-changed")}


def test_a_new_name_that_somebody_has_meanwhile_is_asked_again(
    rembrandts: TestClient,
) -> None:
    """The user did not say yes to making two artists one."""
    client = rembrandts
    answer = yes_to(ask(client, "Rembrandt Harmensz."))
    save(client, {"artist": "Rembrandt Harmensz."}, BLUE_RAY)
    before = stored_names(client)

    refused = save_answer(client, "Rembrandt Harmensz.", answer, year=1642)

    assert _changed(refused)
    # Not even the rest was saved.
    assert detail(client)["year"] is None
    assert stored_names(client) == before
    assert say_yes(client, "Rembrandt Harmensz.")["one_artist_now"]


def test_a_work_that_got_another_artist_meanwhile_is_asked_again(
    rembrandts: TestClient,
) -> None:
    client = rembrandts
    for typed in (REMBRANDT, "Rembrandt Harmensz."):
        answer = yes_to(ask(client, typed))
        save(client, {"artist": "Jan Steen"})
        assert _changed(save_answer(client, typed, answer))
        save(client, {"artist": RIJN})
    assert artists(client) == {RIJN: 2, REMBRANDT: 2, None: 1}


def test_two_whom_wikidata_knows_to_be_two_meanwhile_stay_two(
    client: TestClient,
) -> None:
    match_artist(client, SUNSET, told_by_wikidata(1, en="Claude Monet"))
    match_artist(client, WAVE, from_museum(en="Manet"))
    answer = yes_to(ask(client, "Manet"))
    match_artist(client, WAVE, told_by_wikidata(2, en="Manet"))

    assert _changed(save_answer(client, "Manet", answer))
    # Whatever a program says.
    assert _changed(save_answer(client, "Manet", {**answer, "kind": "own-name"}))
    assert artists(client) == {"Claude Monet": 1, "Manet": 1, None: 3}


def test_an_artist_who_got_another_name_meanwhile_is_asked_again(
    rembrandts: TestClient,
) -> None:
    """Of either one: the works would get a name that the user never read."""
    client = rembrandts
    answer = yes_to(ask(client, REMBRANDT))
    say_yes(client, "Rembrandt Peale", WAVE)
    assert _changed(save_answer(client, REMBRANDT, answer))

    answer = yes_to(ask(client, REMBRANDT))
    say_yes(client, "Jan Steen")
    assert _changed(save_answer(client, REMBRANDT, answer))
    assert artists(client) == {"Jan Steen": 2, "Rembrandt Peale": 2, None: 1}


def test_a_name_that_is_gone_meanwhile_is_asked_again(client: TestClient) -> None:
    save(client, {"artist": RIJN})
    save(client, {"artist": REMBRANDT}, WAVE)
    answer = yes_to(ask(client, REMBRANDT))
    save(client, {"artist": None}, WAVE)

    assert _changed(save_answer(client, REMBRANDT, answer))
    assert artists(client) == {RIJN: 1, None: 4}


@pytest.mark.parametrize("typed", [REMBRANDT, "Rembrandt Harmensz."])
def test_what_became_so_meanwhile_is_saved(rembrandts: TestClient, typed: str) -> None:
    """As when the answer to the first try was lost."""
    client = rembrandts
    answer = yes_to(ask(client, typed))
    assert save_answer(client, typed, answer).is_success

    again = save_answer(client, typed, answer, year=1642)

    assert again.status_code == 200, again.text
    assert (again.json()["artist"], again.json()["year"]) == (typed, 1642)


def test_a_yes_without_another_name_is_refused(rembrandts: TestClient) -> None:
    client = rembrandts
    answer = yes_to(ask(client, REMBRANDT))
    id = detail(client)["id"]
    for changes in ({"year": 1642}, {"artist": None}):
        payload = {**changes, "same_artist": answer}
        assert _changed(client.patch(f"/api/art/{id}", json=payload))
    only = client.patch(f"/api/art/{id}", json={"same_artist": answer})
    assert only.status_code == 422
    wrong = {"artist": REMBRANDT, "same_artist": {"kind": "twins"}}
    assert client.patch(f"/api/art/{id}", json=wrong).status_code == 422


def test_the_question_is_checked(client: TestClient) -> None:
    assert ask_about(client, "sha256:" + "0" * 64, REMBRANDT) is None
    for params in (
        {"work": "x"},
        {"name": "x"},
        {"work": "x", "name": "x" * 201},
        {"work": "x", "name": "x", "language": "xx"},
    ):
        assert client.get("/api/artists/same", params=params).status_code == 422


def test_it_is_asked_by_an_artwork_id_from_before(
    client: TestClient, art_root: Path
) -> None:
    save(client, {"artist": RIJN})
    before = detail(client)["id"]
    make_image(art_root / SUNSET, (9, 9, 9))
    rescan(client)
    assert detail(client)["id"] != before

    question = ask_about(client, before, REMBRANDT)

    assert question is not None and question["kind"] == "new-name"
