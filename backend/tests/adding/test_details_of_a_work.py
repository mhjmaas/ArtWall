"""Taking over the details of a work that hangs, with the origins that it has there."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from support.client import rescan
from support.edit_requests import SUNSET, USER, detail
from support.edit_requests import save as edit
from support.fake_source import Museum
from support.lookup_requests import find_bedroom
from support.pictures_to_add import described, picture, save, saved, sent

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
