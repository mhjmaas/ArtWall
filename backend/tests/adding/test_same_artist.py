"""Another name for the artist of a missing work whose file is added again. A new
picture has no artist to compare with."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.core.codes import told
from support.artist_names import artists, call_artist, in_dutch
from support.client import rescan
from support.copies import missing
from support.edit_requests import BLUE_RAY, SUNSET, detail
from support.edit_requests import save as edit
from support.pictures_to_add import described, lose, mark, picture, put, sent
from support.same_artist import ask, ask_about, yes_to
from support.told_codes import refused_fields

DAWN = "Albums/Dawn.jpg"
BOSCH, JHERONIMUS, EL_BOSCO = "Hieronymus Bosch", "Jheronimus Bosch", "El Bosco"


@pytest.fixture
def lost(client: TestClient, art_root: Path) -> tuple[str, bytes]:
    """The Artwork ID and the file of a missing work by Bosch, who has another one. One
    by El Bosco hangs too."""
    mark(client, "", "art")
    (art_root / BLUE_RAY).write_bytes(picture("PNG"))
    rescan(client)
    for path, artist in {BLUE_RAY: BOSCH, SUNSET: BOSCH, DAWN: EL_BOSCO}.items():
        edit(client, {"artist": artist}, path)
    artwork_id = detail(client, BLUE_RAY)["id"]
    return artwork_id, lose(client, art_root, BLUE_RAY)


def _add(client: TestClient, content: bytes, **details: Any) -> Any:
    answer = put(client, sent(client, content)["id"], returns=True, details=details)
    assert answer.status_code == 200, answer.text
    return answer.json()


def test_the_artist_of_a_missing_work_gets_another_name(
    client: TestClient, lost: tuple[str, bytes]
) -> None:
    artwork_id, content = lost
    question = ask_about(client, artwork_id, JHERONIMUS, "nl")
    assert question is not None
    assert (question["kind"], question["other_works"]) == ("new-name", 1)

    answer = yes_to(question)
    added = _add(client, content, artist=JHERONIMUS, language="nl", same_artist=answer)

    # Artwall is in English, and the form was not.
    assert added["artwork"]["artist"] == BOSCH
    assert added["artwork"]["filename"].startswith(JHERONIMUS)
    assert added["one_artist_now"] == []
    assert artists(client) == {BOSCH: 2, EL_BOSCO: 1}
    assert in_dutch(client) == {JHERONIMUS: 2, EL_BOSCO: 1}


def test_the_artist_of_a_missing_work_becomes_one_with_another(
    client: TestClient, lost: tuple[str, bytes]
) -> None:
    artwork_id, content = lost
    answer = yes_to(ask_about(client, artwork_id, EL_BOSCO))
    assert answer["kind"] == "two-artists"

    added = _add(client, content, artist=EL_BOSCO, same_artist=answer)

    assert added["artwork"]["artist"] == EL_BOSCO
    assert added["one_artist_now"] == [EL_BOSCO, BOSCH]
    assert artists(client) == {EL_BOSCO: 3}


def test_the_artist_of_a_missing_work_gets_the_name_of_another_language(
    client: TestClient, lost: tuple[str, bytes]
) -> None:
    artwork_id, content = lost
    call_artist(client, BOSCH, nl=JHERONIMUS)
    answer = yes_to(ask_about(client, artwork_id, JHERONIMUS))
    assert answer["kind"] == "own-name"

    _add(client, content, artist=JHERONIMUS, same_artist=answer)

    assert artists(client) == {JHERONIMUS: 2, EL_BOSCO: 1}


def test_without_a_yes_only_the_work_that_comes_back_changes(
    client: TestClient, lost: tuple[str, bytes]
) -> None:
    _add(client, lost[1], artist=EL_BOSCO)
    assert artists(client) == {BOSCH: 1, EL_BOSCO: 2}


def test_nothing_is_added_when_the_art_changed_meanwhile(
    client: TestClient, art_root: Path, lost: tuple[str, bytes]
) -> None:
    artwork_id, content = lost
    answer = yes_to(ask_about(client, artwork_id, JHERONIMUS))
    edit(client, {"artist": JHERONIMUS}, DAWN)
    files = sorted(art_root.rglob("*"))

    details = {"artist": JHERONIMUS, "same_artist": answer}
    id = sent(client, content)["id"]
    refused = put(client, id, returns=True, details=details)

    changed = {"artist": told("same-artist-changed")}
    assert refused_fields(refused) == changed
    assert sorted(art_root.rglob("*")) == files
    assert artists(client) == {BOSCH: 1, JHERONIMUS: 1}
    assert missing(client) == (1, 0)
    # The picture still waits, and can be added after another look.
    details["same_artist"] = yes_to(ask_about(client, artwork_id, JHERONIMUS))
    assert put(client, id, returns=True, details=details).is_success
    assert artists(client) == {JHERONIMUS: 3}


def test_a_new_picture_has_no_artist_who_could_be_the_same(
    client: TestClient, lost: tuple[str, bytes]
) -> None:
    answer = yes_to(ask(client, EL_BOSCO))
    details = {"artist": EL_BOSCO, "same_artist": answer}
    id = sent(client, described("At Sea", BOSCH))["id"]

    refused = put(client, id, kind="art", details=details)

    assert refused_fields(refused) == {"artist": told("same-artist-changed")}
    assert artists(client) == {BOSCH: 1, EL_BOSCO: 1}
