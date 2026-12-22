"""Saying who is asking, the way each source asks for it, with the contact address."""

from __future__ import annotations

import asyncio
import logging
import stat
from dataclasses import replace
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from artwall import __version__
from artwall.core.config import Settings
from artwall.lookup.courtesy import Courtesy
from artwall.lookup.search import search
from artwall.lookup.source import STARTING_SOURCES, WIKIDATA, WikidataSites
from support.fake_source import BEDROOM, Museum, open_museum
from support.fake_wikidata import open_wikidata
from support.lookup_requests import (
    CHICAGO,
    CONTACT,
    NO_WIKIDATA,
    PROJECT_PAGE,
    add_museum,
    listed,
    look_up,
    museum_source,
    picture,
    search_as_chicago,
    set_contact,
)

# Identifying Artwall


def museum_like(base: str) -> Museum:
    """Return a museum that is not running, for its addresses only."""
    return Museum(base)


def test_own_source_gets_a_plain_user_agent(client: TestClient, museum: Museum) -> None:
    set_contact(client, CONTACT)
    look_up(client, add_museum(client, museum))
    headers = museum.requests[0]["headers"]
    assert headers["user-agent"] == "Artwall"
    assert CONTACT not in str(headers)


def test_art_institute_gets_the_contact_in_a_header_of_its_own(
    client: TestClient, museum: Museum
) -> None:
    """Its firewall refuses a User-Agent with a link in it."""
    headers = search_as_chicago(client, museum)
    assert headers["user-agent"] == "Artwall"
    assert headers["aic-user-agent"] == f"Artwall ({PROJECT_PAGE})"

    set_contact(client, CONTACT)
    assert search_as_chicago(client, museum)["aic-user-agent"] == f"Artwall ({CONTACT})"

    set_contact(client, "")
    assert (
        search_as_chicago(client, museum)["aic-user-agent"]
        == f"Artwall ({PROJECT_PAGE})"
    )


def test_wikidata_gets_the_version_and_contact_in_the_user_agent(
    tmp_path: Path,
) -> None:
    with open_wikidata() as wikidata:
        courtesy = Courtesy(
            tmp_path, WikidataSites(wikidata.base, wikidata.base, wikidata.base)
        )
        asyncio.run(search(WIKIDATA, "nothing one", courtesy))
        courtesy.contact.set(CONTACT)
        asyncio.run(search(WIKIDATA, "nothing two", courtesy))
    agents = [request["headers"]["user-agent"] for request in wikidata.requests]
    assert agents == [
        f"Artwall/{__version__} ({PROJECT_PAGE})",
        f"Artwall/{__version__} ({CONTACT})",
    ]


def test_own_source_may_have_an_extra_header_with_the_contact(
    client: TestClient, museum: Museum
) -> None:
    """Only for its own servers: a picture somewhere else does not get it."""
    set_contact(client, CONTACT)
    with open_museum() as elsewhere:
        elsewhere.answers["/picture.jpg"] = picture()
        museum.answers["/search"] = {"data": [{**BEDROOM, "image_id": "picture"}]}
        settings = museum.settings(
            header_name="From-Artwall", header_value="Artwall, {contact}"
        )
        settings["fields"]["picture"] = f"{elsewhere.base}/{{image_id}}.jpg"
        response = client.post("/api/sources", json=settings)
        source_id = response.json()["id"]
        [found] = look_up(client, source_id)
        assert client.get(found["picture_url"]).status_code == 200
        assert museum.requests[0]["headers"]["from-artwall"] == f"Artwall, {CONTACT}"
        assert "from-artwall" not in elsewhere.requests[0]["headers"]
    source = listed(client)[source_id]
    assert (source["header_name"], source["receives_contact"]) == (
        "From-Artwall",
        True,
    )


@pytest.mark.parametrize(
    ("name", "value", "field"),
    [
        ("Has Space", "x", "header_name"),
        ("X-Api-Key", "x", "header_name"),
        ("Host", "x", "header_name"),
        ("From", "two\nlines", "header_value"),
        ("From", "", "header_value"),
        ("", "Artwall", "header_value"),
    ],
)
def test_extra_header_is_checked(
    client: TestClient, museum: Museum, name: str, value: str, field: str
) -> None:
    settings = museum.settings(header_name=name, header_value=value)
    response = client.post("/api/sources", json=settings)
    assert response.status_code == 422
    assert [problem["loc"][-1] for problem in response.json()["detail"]] == [field]


def test_wikidata_pictures_on_commons_get_its_user_agent(tmp_path: Path) -> None:
    """Wikimedia asks every client of any of its sites to say who it is."""
    courtesy = Courtesy(tmp_path, NO_WIKIDATA)
    courtesy.contact.set(CONTACT)
    wikidata = museum_source(museum_like("https://www.wikidata.org"), "wikidata")
    own = museum_source(museum_like("https://museum.example"), "own")
    commons = httpx.URL("https://upload.wikimedia.org/a.jpg")
    assert courtesy.headers(wikidata, commons)["User-Agent"] == (
        f"Artwall/{__version__} ({CONTACT})"
    )
    assert courtesy.headers(own, commons) == {"User-Agent": "Artwall"}


def test_pictures_of_the_art_institute_get_the_contact_too(tmp_path: Path) -> None:
    """They are on another server, which refuses who does not say who it is."""
    courtesy = Courtesy(tmp_path, NO_WIKIDATA)
    courtesy.contact.set(CONTACT)
    [chicago] = [one for one in STARTING_SOURCES if one.id == CHICAGO]
    chicago = replace(chicago, header_name="X-Extra", header_value="for the source")
    address = chicago.fields.picture.replace("{image_id}", "2d48")
    assert courtesy.headers(chicago, httpx.URL(address)) == {
        "User-Agent": "Artwall",
        "AIC-User-Agent": f"Artwall ({CONTACT})",
    }

    courtesy.contact.set(None)
    headers = courtesy.headers(chicago, httpx.URL(address))
    assert headers["AIC-User-Agent"] == f"Artwall ({PROJECT_PAGE})"


@pytest.mark.parametrize(
    ("source_id", "address"),
    [
        (CHICAGO, "https://elsewhere.example/a.jpg"),
        (CHICAGO, "http://www.artic.edu/a.jpg"),
        ("own", "https://www.artic.edu/a.jpg"),
    ],
    ids=["another server", "not encrypted", "another source"],
)
def test_no_other_picture_gets_the_contact(
    tmp_path: Path, source_id: str, address: str
) -> None:
    courtesy = Courtesy(tmp_path, NO_WIKIDATA)
    courtesy.contact.set(CONTACT)
    source = museum_source(museum_like("https://museum.example"), source_id)
    assert courtesy.headers(source, httpx.URL(address)) == {"User-Agent": "Artwall"}


def test_the_met_gets_a_plain_user_agent(client: TestClient, museum: Museum) -> None:
    set_contact(client, CONTACT)
    settings = {**museum.settings(), "name": "The Met"}
    assert client.put("/api/sources/the-met", json=settings).status_code == 200
    look_up(client, "the-met")
    assert museum.requests[0]["headers"]["user-agent"] == "Artwall"
    assert CONTACT not in str(museum.requests[0]["headers"])


def test_page_tells_which_sources_receive_the_contact(client: TestClient) -> None:
    sources = listed(client)
    assert sources[CHICAGO]["receives_contact"] is True
    assert sources["the-met"]["receives_contact"] is False


# The contact address


def test_contact_address_is_kept_in_the_data_directory_only(
    client: TestClient, settings: Settings
) -> None:
    assert client.get("/api/lookup/contact").json() == {"address": None}
    assert set_contact(client, f"  {CONTACT} ") == {"address": CONTACT}
    assert client.get("/api/lookup/contact").json() == {"address": CONTACT}
    stored = settings.data_dir / "contact.json"
    assert CONTACT in stored.read_text()
    assert stat.S_IMODE(stored.stat().st_mode) == 0o600
    set_contact(client, "")
    assert client.get("/api/lookup/contact").json() == {"address": None}
    assert not stored.exists()


@pytest.mark.parametrize(
    "address", ["art lover", "art@lover", "a@b@c.org", "x" * 250 + "@a.org"]
)
def test_contact_address_has_to_be_an_email_address(
    client: TestClient, address: str
) -> None:
    response = client.put("/api/lookup/contact", json={"address": address})
    assert response.status_code == 422
    [problem] = response.json()["detail"]
    assert problem["msg"] == "Enter an email address, such as you@example.org."


def test_unreadable_contact_address_is_told_and_not_sent(
    client: TestClient, museum: Museum, settings: Settings
) -> None:
    (settings.data_dir / "contact.json").write_text("{", encoding="utf-8")
    response = client.get("/api/lookup/contact")
    assert response.status_code == 500
    assert response.json()["detail"] == (
        "The contact address in contact.json could not be read."
    )
    assert search_as_chicago(client, museum)["aic-user-agent"] == (
        f"Artwall ({PROJECT_PAGE})"
    )


def test_contact_address_is_never_logged(
    client: TestClient, museum: Museum, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    set_contact(client, CONTACT)
    search_as_chicago(client, museum)
    assert CONTACT not in caplog.text
