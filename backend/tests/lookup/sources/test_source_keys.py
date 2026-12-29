"""Sending the key of a source to where it belongs, and telling it to nobody."""

from __future__ import annotations

import json
import logging

import pytest
from fastapi.testclient import TestClient

from artwall.core.codes import told
from support.fake_source import Answer, Museum, open_museum, run_test

SECRET = "s3cret/key+of=user"
QUOTED_SECRET = "s3cret%2Fkey%2Bof%3Duser"


def test_key_goes_where_the_address_says(client: TestClient, museum: Museum) -> None:
    """Either in its place, or in a header."""
    address = f"{museum.base}/search?q={{query}}&apikey={{key}}"
    assert run_test(client, museum, search_address=address, key=SECRET)["first"]
    assert museum.requests[-1]["query"]["apikey"] == [SECRET]
    assert "x-api-key" not in museum.requests[-1]["headers"]

    assert run_test(client, museum, key=SECRET)["first"]
    assert museum.requests[-1]["headers"]["x-api-key"] == SECRET

    report = run_test(client, museum, search_address=address)
    assert report["problem"] == "key"
    assert len(museum.requests) == 2


def test_key_is_not_sent_along_to_another_server(
    client: TestClient, museum: Museum
) -> None:
    """A redirect takes only the search with it."""
    with open_museum() as other:
        museum.answers["/search"] = Answer(
            {}, 302, {"Location": f"{other.base}/search?q=x"}
        )
        assert run_test(client, museum, key=SECRET)["first"]["title"] == "The Bedroom"
        assert "x-api-key" in museum.requests[-1]["headers"]
        assert "x-api-key" not in other.requests[-1]["headers"]


def test_redirect_with_the_key_in_it_stops(client: TestClient, museum: Museum) -> None:
    """The key in an address does not go on to another server either."""
    address = f"{museum.base}/search?q={{query}}&apikey={{key}}"
    with open_museum() as other:
        target = f"{other.base}/search?q=x&apikey={QUOTED_SECRET}"
        museum.answers["/search"] = Answer({}, 302, {"Location": target})
        report = run_test(client, museum, search_address=address, key=SECRET)
        assert report["problem"] == "address"
        assert report["message"] == told(
            "address-sends-key-on", address="search", host="127.0.0.1"
        )
        assert other.requests == []


def test_short_key_is_not_repeated(client: TestClient, museum: Museum) -> None:
    """It is taken out where it stands by itself, and words keep their letters."""
    museum.answers["/search"] = {
        "data": [{"title": "Scarlet", "artist": "key car", "link": "http://a/?k=car"}]
    }
    fields = {"title": "title", "artist": "artist", "link": "link"}
    first = run_test(client, museum, key="car", fields=fields)["first"]
    assert (first["title"], first["artist"], first["link"]) == ("Scarlet", None, None)


def test_key_is_never_told(
    client: TestClient, museum: Museum, caplog: pytest.LogCaptureFixture
) -> None:
    """Neither an error, nor a log, nor what the source repeats has it."""
    caplog.set_level(logging.DEBUG)
    address = f"{museum.base}/search?q={{query}}&apikey={{key}}"
    echo = {
        "id": 1,
        "title": f"Key {SECRET}",
        "link": f"https://museum.example/?apikey={QUOTED_SECRET}",
        SECRET: "",
    }
    answers = [
        Answer({}, 401),
        Answer({}, 500),
        Answer(b"<html>"),
        Answer({}, 302, {"Location": f"ftp://{QUOTED_SECRET}/"}),
        Answer({"data": [echo]}),
        Answer({"data": [{SECRET: 1}]}),
        Answer({SECRET: 1}),
        Answer(json.dumps({"data": [echo]}).replace("/", "\\/").encode()),
        Answer(json.dumps({"data": [echo], SECRET: 1}).encode("utf-16")),
        Answer({"data": [{"title": SECRET.replace("/", "&#47;")}, {"title": "A"}]}),
    ]
    texts = []
    for answer in answers:
        museum.answers["/search"] = answer
        fields = {"title": "title", "link": "link"}
        for place in (address, f"{museum.base}/search?q={{query}}"):
            texts.append(
                json.dumps(
                    run_test(
                        client, museum, search_address=place, key=SECRET, fields=fields
                    )
                )
            )
    texts.append(
        json.dumps(
            run_test(
                client,
                museum,
                search_address="http://127.0.0.1:9/{query}/{key}",
                key=SECRET,
            )
        )
    )
    assert "key-refused" in texts[0]
    for text in (*texts, caplog.text):
        assert SECRET not in text and QUOTED_SECRET not in text
