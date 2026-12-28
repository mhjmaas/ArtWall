"""Taking over the details of a work that hangs, with the origins that it has there."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import CURATOR, Origin
from artwall.artworks.origins import FILE as ORIGIN_FILE
from artwall.artworks.origins import USER as ORIGIN_USER
from artwall.artworks.texts import Text
from support.artist_names import call_artist
from support.client import rescan
from support.edit_requests import SUNSET, USER, detail
from support.edit_requests import save as edit
from support.fake_source import Museum
from support.language_requests import speak
from support.lookup_requests import find_bedroom
from support.pictures_to_add import described, mark, picture, save, saved, sent
from support.work_texts import give_texts, titled

FILE = {"type": "file"}


def described_work(client: TestClient, museum: Museum) -> dict[str, Any]:
    """Return a work of which each detail came from somewhere else."""
    found = find_bedroom(client, museum)
    reference = found["reference"]
    return edit(
        client,
        {
            "title": "The Bedroom",
            "artist": "Vincent",
            "style": found["style"],
            "description": "Two chairs.\n\nAnd a bed.",
            "tags": ["beds", "mine"],
            "collections": ["Top 10"],
            "found": {
                "title": reference,
                "style": reference,
                "tags": {"beds": reference},
            },
        },
    )


def from_work(work: dict[str, Any], *fields: str) -> dict[str, Any]:
    """Return details of a work as the page sends them once they are taken over."""
    id = work["id"]
    names = {
        field: {name: id for name in work[field]}
        for field in ("tags", "collections")
        if field in fields
    }
    single = {field: id for field in fields if field not in names}
    return {
        **{field: work[field] for field in fields},
        "found": {**single, **names},
    }


ALL = ("title", "artist", "style", "description", "tags", "collections")


def test_each_value_keeps_the_origin_that_it_has_there(
    client: TestClient, museum: Museum
) -> None:
    work = described_work(client, museum)
    added = saved(client, sent(client, picture())["id"], **from_work(work, *ALL))
    new = added["artwork"]
    for field in ALL:
        assert new[field] == work[field]
        assert new["origins"][field] == work["origins"][field], field
    assert new["origins"]["title"]["name"] == "Museum"
    assert new["origins"]["title"]["link"]
    assert new["origins"]["artist"] == USER
    assert new["origins"]["tags"]["beds"]["name"] == "Museum"
    assert new["origins"]["tags"]["mine"] == USER
    # What the work has besides them is its own.
    assert not new["favorite"]
    assert new["curators_notes"] is None
    # The art root has nothing to say about them.
    rescan(client)
    assert client.get(f"/api/art/{new['id']}").json() == new


def test_what_its_file_told_is_still_from_a_file(client: TestClient) -> None:
    work = saved(client, sent(client, described("At Sea", "Ada", "Regatta;Fog"))["id"])[
        "artwork"
    ]
    new = saved(
        client,
        sent(client, picture())["id"],
        **from_work(work, "title", "artist", "tags"),
    )["artwork"]
    origins = new["origins"]
    assert (origins["title"], origins["artist"]) == (FILE, FILE)
    assert origins["tags"] == {"Regatta": FILE, "Fog": FILE}
    rescan(client)
    assert client.get(f"/api/art/{new['id']}").json() == new


def test_a_value_that_the_picture_told_too_gets_the_origin_of_the_work(
    client: TestClient, museum: Museum
) -> None:
    work = described_work(client, museum)
    id = sent(client, described("The Bedroom", "Somebody", "Regatta"))["id"]
    new = saved(client, id, **from_work(work, "title"))["artwork"]
    assert new["origins"]["title"] == work["origins"]["title"]
    assert new["origins"]["artist"] == FILE
    # But not when the work does not have it.
    other = sent(client, described("At Sea", "Somebody", "Fog"))["id"]
    sends = {"title": "At Sea", "found": {"title": work["id"]}}
    assert saved(client, other, **sends)["artwork"]["origins"]["title"] == FILE


def test_a_value_that_the_work_does_not_have_is_the_users(
    client: TestClient, museum: Museum
) -> None:
    """Whatever the page says, and also when the work changed meanwhile."""
    work = described_work(client, museum)
    sends = from_work(work, *ALL)
    edit(client, {"title": "Another", "description": None})
    sends["tags"] = [*sends["tags"], "extra"]
    sends["found"]["tags"]["extra"] = work["id"]
    sends["found"]["year"] = work["id"]
    new = saved(client, sent(client, picture())["id"], year=1888, **sends)["artwork"]
    origins = new["origins"]
    for field in ("title", "description", "year"):
        assert origins[field] == USER, field
    assert origins["tags"]["extra"] == USER
    assert origins["style"]["name"] == "Museum"


def test_values_of_a_work_that_is_gone_are_the_users(client: TestClient) -> None:
    gone = {"id": f"sha256:{'0' * 64}", "title": "At Sea", "tags": ["Sea"]}
    new = saved(
        client, sent(client, picture())["id"], **from_work(gone, "title", "tags")
    )["artwork"]
    assert new["origins"]["title"] == USER
    assert new["origins"]["tags"] == {"Sea": USER}


def test_the_kind_does_not_come_along(client: TestClient) -> None:
    id = sent(client, picture())["id"]
    refused = save(client, id, title="x", found={"kind": detail(client, SUNSET)["id"]})
    assert refused.status_code == 422


def in_two_languages(client: TestClient) -> dict[str, Any]:
    """Return a work whose title comes from a source in English and is translated, and
    whose description a user wrote in Dutch."""
    mark(client, "", "art")
    english = Text("At Sea", Origin("source", "The Met"))
    dutch = Text("Op zee", CURATOR, made_from="en")
    others = {"de": Text("Auf See", CURATOR), "und": Text("IMG 1", ORIGIN_FILE)}
    give_texts(client, "title", en=english, nl=dutch, **others)
    give_texts(client, "description", nl=Text("Een boot.", ORIGIN_USER))
    return detail(client)


@pytest.mark.parametrize("language", ["en", "nl"])
def test_its_texts_come_in_every_language_each_with_its_origin(
    client: TestClient, language: str
) -> None:
    """Whichever one the form shows. The one that shows names the file, and what the
    picture told in no language stays below."""
    speak(client, language)
    work = in_two_languages(client)
    id = sent(client, described("IMG 7", "Ada"))["id"]
    taken = from_work(work, "title", "description")

    new = saved(client, id, **taken)["artwork"]

    path = new["relative_path"]
    assert titled(client, path) == {"en": "At Sea", "nl": "Op zee", "und": "IMG 7"}
    assert new["filename"] == f"Ada - {work['title']}.jpg"
    speak(client, "nl")
    dutch = detail(client, path)
    assert (dutch["title"], dutch["description"]) == ("Op zee", "Een boot.")
    assert (dutch["origins"]["title"], dutch["origins"]["description"]) == (
        CURATOR.as_dict(),
        USER,
    )
    # Neither of the two is newer than the other.
    assert dutch["texts"]["title"]["made_from"] == "en"
    assert dutch["texts"]["title"]["outdated"] is False
    speak(client, "en")
    english = detail(client, path)
    assert english["origins"]["title"] == {"type": "source", "name": "The Met"}
    # It is only there in Dutch.
    assert english["texts"]["description"]["language"] == "nl"


def test_the_form_can_have_been_opened_in_another_language(client: TestClient) -> None:
    """Artwall was switched since, and the page still has the work as the form does."""
    in_two_languages(client)
    edit(client, {"artist": "Hieronymus Bosch"})
    call_artist(client, "Hieronymus Bosch", nl="Jheronimus Bosch")
    asked = client.get(f"/api/art/{detail(client)['id']}", params={"language": "nl"})
    taken = from_work(asked.json(), "title", "artist")
    assert taken["title"] == "Op zee"

    id = sent(client, picture())["id"]
    new = saved(client, id, **taken, language="nl")["artwork"]

    assert (new["title"], new["artist"]) == ("At Sea", "Hieronymus Bosch")
    assert new["origins"]["title"]["name"] == "The Met"
    assert new["filename"] == "Jheronimus Bosch - Op zee.jpg"


def test_an_outdated_text_and_what_it_was_made_from_stay_behind(
    client: TestClient,
) -> None:
    mark(client, "", "art")
    give_texts(
        client,
        "title",
        en=Text("Old", Origin("source", "The Met"), outdated=True),
        nl=Text("Op zee", CURATOR, made_from="en"),
    )
    speak(client, "nl")
    id = sent(client, picture())["id"]
    new = saved(client, id, **from_work(detail(client), "title"))["artwork"]
    assert titled(client, new["relative_path"]) == {"nl": "Op zee"}
    assert new["texts"]["title"]["made_from"] is None


def test_an_outdated_translation_stays_outdated(client: TestClient) -> None:
    """Beside its original, which says something else by now."""
    mark(client, "", "art")
    english = Text("At Sea", Origin("source", "The Met"))
    dutch = Text("In de haven", CURATOR, made_from="en", outdated=True)
    give_texts(client, "title", en=english, nl=dutch)
    speak(client, "nl")
    id = sent(client, picture())["id"]
    new = saved(client, id, **from_work(detail(client), "title"))["artwork"]
    assert titled(client, new["relative_path"]) == {"en": "At Sea", "nl": "In de haven"}
    facts = new["texts"]["title"]
    assert (facts["outdated"], facts["missing"]) == (True, True)


def test_a_title_is_saved_as_the_form_shows_it(client: TestClient) -> None:
    """The user typed it in other capitals than the work has."""
    edit(client, {"title": "HARBOR AT NIGHT"})
    work = detail(client)
    typed = {"title": "Harbor at Night", "artist": "Ada"}
    sends = {**typed, "found": {"title": work["id"]}}
    new = saved(client, sent(client, picture())["id"], **sends)["artwork"]
    assert new["title"] == "Harbor at Night"
    assert new["filename"] == "Ada - Harbor at Night.jpg"
