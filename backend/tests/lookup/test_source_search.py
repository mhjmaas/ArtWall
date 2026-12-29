"""Searching a source, seen through the test of its settings."""

from __future__ import annotations

import asyncio
import gzip
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.core.codes import ToldCode, told
from artwall.lookup.asking import client as source_client
from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.exceptions import SourceError
from artwall.lookup.results.picture import fetch_small_picture
from support.fake_source import BEDROOM, Answer, Museum, open_museum, run_test
from support.lookup_requests import NO_WIKIDATA, museum_source

SEARCH: dict[str, Any] = {"address": "search", "host": "127.0.0.1"}
"""Where the search is, in what the server tells of it."""


def two_steps(museum: Museum, **changes: object) -> dict[str, Any]:
    """Return settings for a search that only answers with IDs."""
    return {
        "results_path": "objectIDs",
        "details_address": f"{museum.base}/objects/{{id}}",
        **changes,
    }


def test_result_is_read_by_the_mapping(client: TestClient, museum: Museum) -> None:
    """Text comes without markup, tags once each, and addresses filled in."""
    answer = run_test(client, museum, words="beds & chairs/ü")
    assert answer["problem"] is None
    assert answer["message"] == told(
        "source-works",
        title="The Bedroom",
        facts=["Vincent van Gogh", "1889"],
        lacks=[],
    )
    assert answer["first"] == {
        "title": "The Bedroom",
        "artist": "Vincent van Gogh",
        "year": 1889,
        "style": "Post-Impressionism",
        "description": "His room in Arles & its bed.\n\nOne of 3.",
        "tags": ["beds", "interiors", "oil"],
        "picture": "https://pictures.example/6644/829f/full.jpg",
        "link": "https://museum.example/works/28560",
    }
    [request] = museum.requests
    assert request["query"] == {"q": ["beds & chairs/ü"]}
    assert request["headers"]["user-agent"] == "Artwall"
    assert "cookie" not in request["headers"]


def test_paths_go_into_objects_and_lists(client: TestClient, museum: Museum) -> None:
    """A path may have several levels, with [] for every item of a list."""
    work = {
        "titles": [{"text": "Waves"}, {"text": "Golven"}],
        "maker": {"name": "Ada"},
        "tags": [{"term": "sea"}, {"term": None}, {"other": 1}, {"term": "wind"}],
        "pictures": [],
    }
    museum.answers["/search"] = {"data": {"items": [{"work": work}]}}
    first = run_test(
        client,
        museum,
        results_path="data.items[].work",
        fields={
            "title": "titles[].text",
            "artist": "maker.name",
            "year": "maker.born",
            "tags": "tags[].term",
            "picture": "https://pictures.example/{pictures[].id}.jpg",
            "description": "By {maker.name}",
        },
    )["first"]
    assert first["title"] == "Waves"
    assert first["artist"] == "Ada"
    assert first["tags"] == ["sea", "wind"]
    assert first["description"] == "By Ada"
    assert first["picture"] is None and first["year"] is None
    assert first["style"] is None and first["link"] is None


@pytest.mark.parametrize(
    ("value", "year"),
    [
        (1889, 1889),
        (1889.0, 1889),
        ("1889", 1889),
        ("c. 1885", 1885),
        ("1503–1506", 1503),
        ("1889-09-05", 1889),
        ("1880s", 1880),
        ("79", 79),
        (-500, None),
        ("200 B.C.", None),
        ("19th century", None),
        ("123456", None),
        (9999, None),
        (True, None),
        (["", "1700"], 1700),
        ({"year": 1889}, None),
        (None, None),
    ],
)
def test_years_are_read_with_sense(
    client: TestClient, museum: Museum, value: object, year: int | None
) -> None:
    """What is not a year that an artwork can have stays empty."""
    museum.answers["/search"] = {"data": [{**BEDROOM, "date_start": value}]}
    assert run_test(client, museum)["first"]["year"] == year


def test_found_text_is_not_trusted(client: TestClient, museum: Museum) -> None:
    """Scripts go, long text is cut, and only web addresses are links."""
    museum.answers["/search"] = {
        "data": [
            {
                "id": 1,
                "title": "A<script>alert(1)</script> b\u0000\ud800<img src=x onerror=y>",
                "artist_title": "A" * 900,
                "short_description": "word " * 9_000,
                "term_titles": [*(f"tag {n}" for n in range(200)), "x" * 101],
                "image_id": "../{id}?a=b",
                "page": "javascript:alert(1)",
            }
        ]
    }
    fields = {**museum.settings()["fields"], "link": "page"}
    first = run_test(client, museum, fields=fields)["first"]
    assert first["title"] == "A b"
    assert len(first["artist"]) == 200
    assert len(first["description"]) <= 10_000
    assert first["description"].endswith("word…")
    assert first["tags"] == [f"tag {n}" for n in range(50)]
    assert first["picture"].startswith("https://pictures.example/")
    assert "?" not in first["picture"]
    assert first["link"] is None


@pytest.mark.parametrize(
    "broken",
    [
        "https://xn--a/x.jpg",
        "https://a:99999/",
        "https://a/\ud800",
        "\ud800",
        "http://[",
    ],
)
def test_broken_address_is_no_address(
    client: TestClient, museum: Museum, broken: str
) -> None:
    """One odd value does not cost the other results."""
    museum.answers["/search"] = {"data": [{**BEDROOM, "page": broken}]}
    for link in ("page", "https://museum.example/{page}"):
        fields = {"title": "title", "link": link}
        assert run_test(client, museum, fields=fields)["first"]["title"]
    museum.answers["/search"] = {"data": [broken, "works"]}
    museum.answers["/objects/works"] = BEDROOM
    answer = run_test(client, museum, **two_steps(museum, results_path="data"))
    assert answer["first"]["title"] == "The Bedroom"


def test_details_come_in_a_second_step(client: TestClient, museum: Museum) -> None:
    """Ten results at most are asked for, and one that fails is left out."""
    museum.answers["/search"] = {"total": 30, "objectIDs": list(range(1, 31))}
    for number in range(2, 31):
        museum.answers[f"/objects/{number}"] = {**BEDROOM, "title": f"Work {number}"}
    answer = run_test(client, museum, **two_steps(museum))
    assert answer["first"]["title"] == "Work 2"
    assert sorted(museum.paths) == sorted(
        ["/search", *(f"/objects/{number}" for number in range(1, 11))]
    )


def test_details_also_go_by_the_id_of_a_result(
    client: TestClient, museum: Museum
) -> None:
    """The ID is encoded, so that it stays a part of the address."""
    museum.answers["/search"] = {"data": [{"id": "a/../b?c"}]}
    museum.answers["/objects/a%2F..%2Fb%3Fc"] = BEDROOM
    answer = run_test(client, museum, **two_steps(museum, results_path="data"))
    assert answer["first"]["title"] == "The Bedroom"


@pytest.mark.parametrize("nothing", [None, []])
def test_no_results_is_no_problem(
    client: TestClient, museum: Museum, nothing: object
) -> None:
    """The Met says null when nothing matches."""
    museum.answers["/search"] = {"total": 0, "objectIDs": nothing}
    answer = run_test(client, museum, **two_steps(museum))
    assert answer["problem"] is None and answer["first"] is None
    assert answer["message"] == told("source-found-nothing", words="the bedroom")


def test_fields_that_no_result_has_are_told(client: TestClient, museum: Museum) -> None:
    """The source works, but the user may have mistyped a field."""
    fields = {**museum.settings()["fields"], "year": "yeer", "style": "stile"}
    answer = run_test(client, museum, fields=fields)
    assert answer["problem"] is None
    assert answer["message"]["code"] == "source-works"
    assert answer["message"]["values"]["lacks"] == ["year", "style"]


def test_wrong_settings_are_told_apart(client: TestClient, museum: Museum) -> None:
    """The message says which part is wrong, and what there is instead."""
    wrong_title = {**museum.settings()["fields"], "title": "titel"}
    for changes, part, message in [
        (
            {"search_address": f"{museum.base}/x?{{query}}"},
            "address",
            told("address-empty", **SEARCH),
        ),
        (
            {"search_address": "http://127.0.0.1:9/{query}"},
            "address",
            told("address-unreachable", **SEARCH),
        ),
        (
            {"results_path": "date"},
            "results",
            told("results-not-there", path="date", names=["data"]),
        ),
        ({"results_path": ""}, "results", told("results-not-itself", names=["data"])),
        (
            {"results_path": "data[].id"},
            "results",
            told("results-not-complete", path="data[].id"),
        ),
        (
            {"fields": wrong_title},
            "mapping",
            told("title-not-there", field="titel", names=[*BEDROOM]),
        ),
        (
            {"details_address": f"{museum.base}/x/{{id}}"},
            "address",
            told("address-empty", address="details", host="127.0.0.1"),
        ),
    ]:
        answer = run_test(client, museum, **changes)
        assert answer["problem"] == part, answer
        assert answer["message"] == message
        assert answer["first"] is None


@pytest.mark.parametrize(
    ("answer", "part", "message"),
    [
        (Answer({}, 401), "key", told("key-may-be-needed", **SEARCH)),
        (Answer({}, 403), "key", told("key-may-be-needed", **SEARCH)),
        (Answer({}, 429), "busy", told("source-busy", source="", seconds=5)),
        (Answer({}, 500), "address", told("address-error", **SEARCH, status=500)),
        (Answer(b"<html>"), "address", told("address-not-json", **SEARCH)),
        (Answer(b"\xff\xfe\xff"), "address", told("address-not-json", **SEARCH)),
        (Answer(b"[" * 100_000), "address", told("address-not-json", **SEARCH)),
        (Answer(b" " * 3_000_001), "address", told("address-too-much", **SEARCH)),
        (
            Answer(gzip.compress(b"{}"), headers={"Content-Encoding": "gzip"}),
            "address",
            told("address-compressed", **SEARCH),
        ),
        (
            Answer({}, 302, {"Location": "/search"}),
            "address",
            told("address-redirects", **SEARCH),
        ),
        (
            Answer({}, 302, {"Location": "file:///etc/hosts"}),
            "address",
            told("address-leads-nowhere", **SEARCH),
        ),
        (
            Answer({}, 302, {"Location": "http://a:99999/"}),
            "address",
            told("address-leads-nowhere", **SEARCH),
        ),
        (
            Answer([1, 2]),
            "results",
            told("results-not-there", path="data", names=[]),
        ),
        (
            Answer({"data": "text"}),
            "results",
            told("results-not-there", path="data", names=["data"]),
        ),
        (
            Answer({"data": [1, 2]}),
            "results",
            told("results-not-complete", path="data"),
        ),
    ],
)
def test_bad_answers_are_explained(
    client: TestClient, museum: Museum, answer: Answer, part: str, message: ToldCode
) -> None:
    """Nothing that a source answers is an error of Artwall itself."""
    museum.answers["/search"] = answer
    report = run_test(client, museum)
    assert (report["problem"], report["first"]) == (part, None)
    assert report["message"] == message


def test_a_refused_picture_elsewhere_is_not_blamed_on_a_key(
    tmp_path: Path, museum: Museum
) -> None:
    """The key only goes to the servers of the source."""
    source = replace(museum_source(museum), key="s3cret")
    courtesy = Courtesy(tmp_path, NO_WIKIDATA)
    with open_museum() as elsewhere:
        elsewhere.answers["/a.jpg"] = Answer(status=403)
        with pytest.raises(SourceError) as refused:
            asyncio.run(
                fetch_small_picture(source, f"{elsewhere.base}/a.jpg", courtesy)
            )
        assert "x-api-key" not in elsewhere.requests[0]["headers"]
    assert refused.value.part == "address"
    assert str(refused.value) == (
        "The picture address did not work: 127.0.0.1 refused to answer."
    )


def drip(send: Callable[[bytes], object]) -> None:
    """Send a little at a time, so that no single wait is long."""
    for _ in range(100):
        send(b" ")
        time.sleep(0.05)


@pytest.mark.parametrize("stream", [lambda _: time.sleep(2), drip])
def test_slow_source_is_given_up(
    client: TestClient,
    museum: Museum,
    monkeypatch: pytest.MonkeyPatch,
    stream: Callable[[Callable[[bytes], object]], None],
) -> None:
    """The limit is for the whole answer, however it trickles in."""
    monkeypatch.setattr(source_client, "REQUEST_SECONDS", 0.4)
    museum.answers["/search"] = Answer(stream=stream)
    started = time.monotonic()
    report = run_test(client, museum)
    assert time.monotonic() - started < 1.5
    assert report["problem"] == "address"
    assert report["message"] == told("address-slow", **SEARCH)
