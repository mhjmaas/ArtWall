"""Compressed answers: asked for where Wikimedia wants it, and never too large."""

from __future__ import annotations

import asyncio
import gzip
import json
from pathlib import Path

import pytest

from artwall.lookup.asking.client import MAX_ANSWER_BYTES, SourceClient
from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.exceptions import SourceError
from support.fake_source import Answer, Museum
from support.lookup_requests import CHICAGO, NO_WIKIDATA, museum_source, picture

COMPRESSED = {"Content-Encoding": "gzip"}
WORK = {"title": "The Bedroom"}
PACKED_WORK = gzip.compress(json.dumps(WORK).encode())


def fetch(tmp_path: Path, museum: Museum, source_id: str = "wikidata") -> object:
    """Return the answer of the museum, in place of the source with this ID."""

    async def ask() -> object:
        source = museum_source(museum, source_id)
        async with SourceClient(source, Courtesy(tmp_path, NO_WIKIDATA)) as client:
            return await client.fetch(f"{museum.base}/search", "search")

    return asyncio.run(ask())


@pytest.mark.parametrize("source_id", ["wikidata", "wikipedia"])
def test_wikimedia_is_asked_for_compressed_answers(
    tmp_path: Path, museum: Museum, source_id: str
) -> None:
    museum.answers["/search"] = Answer(PACKED_WORK, headers=COMPRESSED)
    assert fetch(tmp_path, museum, source_id) == WORK
    assert museum.requests[0]["headers"]["accept-encoding"] == "gzip"


def test_an_answer_that_is_not_compressed_after_all_is_read(
    tmp_path: Path, museum: Museum
) -> None:
    museum.answers["/search"] = WORK
    assert fetch(tmp_path, museum) == WORK


@pytest.mark.parametrize("source_id", ["own", CHICAGO, "the-met"])
def test_other_sources_are_not_asked_for_compressed_answers(
    tmp_path: Path, museum: Museum, source_id: str
) -> None:
    museum.answers["/search"] = WORK
    assert fetch(tmp_path, museum, source_id) == WORK
    assert museum.requests[0]["headers"]["accept-encoding"] == "identity"


def test_pictures_are_not_asked_for_compressed(tmp_path: Path, museum: Museum) -> None:
    """They are compressed already."""
    museum.answers["/a.jpg"] = picture()

    async def ask() -> bytes:
        source = museum_source(museum, "wikidata")
        async with SourceClient(source, Courtesy(tmp_path, NO_WIKIDATA)) as client:
            return await client.fetch_picture(f"{museum.base}/a.jpg")

    assert asyncio.run(ask()) == picture().body
    assert museum.requests[0]["headers"]["accept-encoding"] == "identity"


def test_an_answer_of_exactly_the_limit_is_read(tmp_path: Path, museum: Museum) -> None:
    body = json.dumps("a" * (MAX_ANSWER_BYTES - 2)).encode()
    assert len(body) == MAX_ANSWER_BYTES
    museum.answers["/search"] = Answer(gzip.compress(body), headers=COMPRESSED)
    assert fetch(tmp_path, museum) == "a" * (MAX_ANSWER_BYTES - 2)


@pytest.mark.parametrize(
    ("body", "words"),
    [
        (gzip.compress(b" " * (MAX_ANSWER_BYTES + 1)), "sent too much at once"),
        (gzip.compress(b" " * 200_000_000, compresslevel=1), "sent too much at once"),
        (PACKED_WORK[:-10], "damaged"),
        (PACKED_WORK + b"more", "damaged"),
        (b"no gzip at all", "damaged"),
    ],
    ids=["one byte over", "a bomb", "cut off", "with more after it", "not gzip"],
)
def test_bad_compressed_answers_are_refused(
    tmp_path: Path, museum: Museum, body: bytes, words: str
) -> None:
    """The limit is for what comes out, because little can become a lot."""
    museum.answers["/search"] = Answer(body, headers=COMPRESSED)
    with pytest.raises(SourceError, match=words):
        fetch(tmp_path, museum)


def test_another_compression_is_refused(tmp_path: Path, museum: Museum) -> None:
    museum.answers["/search"] = Answer(b"x", headers={"Content-Encoding": "br"})
    with pytest.raises(SourceError, match="was not asked for"):
        fetch(tmp_path, museum)


@pytest.mark.parametrize("body", [PACKED_WORK, b""], ids=["with text", "empty"])
def test_a_busy_answer_may_be_compressed(
    tmp_path: Path, museum: Museum, body: bytes
) -> None:
    headers = {**COMPRESSED, "Retry-After": "30"}
    museum.answers["/search"] = Answer(body, 429, headers)
    with pytest.raises(SourceError, match="Try again in 30 seconds"):
        fetch(tmp_path, museum)
