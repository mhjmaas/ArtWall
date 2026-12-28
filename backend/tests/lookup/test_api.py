"""Looking up an artwork in one source, and the pictures of what was found."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from artwall.core.codes import told
from artwall.core.config import Settings
from artwall.lookup.asking import client as source_client
from support.fake_source import BEDROOM, Answer, Museum
from support.lookup_requests import (
    PICTURE_PATH,
    add_museum,
    find_bedroom,
    look_up,
    picture,
)


def test_results_have_what_the_form_needs(client: TestClient, museum: Museum) -> None:
    """Only the words go to the source, and each result gets its own reference."""
    museum.answers["/search"] = {"data": [BEDROOM, {"title": "Chair"}]}
    source_id = add_museum(client, museum)
    assert museum.requests == []

    bedroom, chair = look_up(client, source_id, "  the   bedroom ")
    assert bedroom == {
        "reference": bedroom["reference"],
        "title": "The Bedroom",
        "artist": "Vincent van Gogh",
        "year": 1889,
        "style": "Post-Impressionism",
        "description": "His room in Arles & its bed.\n\nOne of 3.",
        "tags": ["beds", "interiors", "oil"],
        "picture_url": f"/api/lookup/pictures/{bedroom['reference']}",
        "picture_not_shared": False,
        "link": "https://museum.example/works/28560",
        "has_more": False,
        # Nobody knows the language of a source that the user added.
        "titles": {"und": "The Bedroom"},
        "artist_names": {"und": "Vincent van Gogh"},
        "descriptions": {"und": bedroom["description"]},
    }
    assert chair["picture_url"] is None
    assert chair["reference"] != bedroom["reference"]
    [request] = museum.requests
    assert request["query"] == {"q": ["the bedroom"]}


def test_a_search_that_does_not_work_tells_why(
    client: TestClient, museum: Museum
) -> None:
    """The message is for the user, as with a test of the source."""
    source_id = add_museum(client, museum)
    address = f"/api/sources/{source_id}/search"
    museum.answers["/search"] = Answer(status=500)
    failed = client.post(address, json={"words": "bed"})
    assert failed.status_code == 502
    assert failed.json()["detail"] == told(
        "address-error", address="search", host="127.0.0.1", status=500
    )
    for words in ("", " ", "x" * 501, None):
        refused = client.post(address, json={"words": words})
        assert refused.status_code == 422
        assert refused.json()["detail"][0]["loc"] == ["body", "words"]
    missing = client.post("/api/sources/none/search", json={"words": "bed"})
    assert missing.status_code == 404
    assert missing.json()["detail"] == told("source-removed")
    client.put(f"/api/sources/{source_id}/enabled", json={"enabled": False})
    switched_off = client.post(address, json={"words": "bed"})
    assert switched_off.status_code == 409
    assert switched_off.json()["detail"] == told("source-switched-off")
    assert len(museum.requests) == 1


def test_picture_comes_small_and_made_again(
    client: TestClient, museum: Museum, settings: Settings, art_root: Path
) -> None:
    """It is fetched only when asked for, without the key, and kept in the data
    directory only, with no key in what is kept."""
    before = sorted(settings.data_dir.rglob("*")), sorted(art_root.rglob("*"))
    museum.answers[PICTURE_PATH] = picture()
    source_id = add_museum(client, museum, key="s3cret-key-of-the-user")
    [found] = look_up(client, source_id)
    assert museum.paths == ["/search"]

    response = client.get(found["picture_url"])
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/webp"
    with Image.open(BytesIO(response.content)) as image:
        assert (image.format, image.size) == ("WEBP", (400, 300))
    assert museum.paths == ["/search", PICTURE_PATH]
    assert "x-api-key" not in museum.requests[1]["headers"]
    # The small copy was kept.
    assert client.get(found["picture_url"]).content == response.content
    assert museum.paths == ["/search", PICTURE_PATH]
    after = sorted(settings.data_dir.rglob("*")), sorted(art_root.rglob("*"))
    kept = settings.data_dir / "source-answers"
    new = [p for p in after[0] if p.name != "sources.json" and kept not in p.parents]
    assert new == sorted([*before[0], kept])
    assert sorted(path.suffix for path in kept.iterdir()) == [".json", ".webp"]
    assert all(b"s3cret" not in path.read_bytes() for path in kept.iterdir())
    assert after[1] == before[1]


def test_only_pictures_that_were_found_are_fetched(
    client: TestClient, museum: Museum
) -> None:
    """An address in place of a reference leads nowhere."""
    for reference in ("none", f"{museum.base}{PICTURE_PATH}", "..%2F..%2Fsources"):
        assert client.get(f"/api/lookup/pictures/{reference}").status_code == 404
    assert museum.requests == []


@pytest.mark.parametrize(
    "answer",
    [
        Answer(status=403),
        Answer(b"<html>No picture</html>", headers={"Content-Type": "image/jpeg"}),
        Answer(b'<svg xmlns="http://www.w3.org/2000/svg"/>'),
        Answer(picture().body[:400]),
        picture((9000, 5000), "PNG"),
        Answer(status=302, headers={"Location": PICTURE_PATH}),
        Answer(status=302, headers={"Location": "file:///etc/passwd"}),
    ],
    ids=["refused", "page", "svg", "cut off", "huge", "circle", "file"],
)
def test_what_is_no_usable_picture_is_not_passed_on(
    client: TestClient, museum: Museum, answer: Answer
) -> None:
    """The page shows its own placeholder then."""
    museum.answers[PICTURE_PATH] = answer
    found = find_bedroom(client, museum)
    response = client.get(found["picture_url"])
    assert response.status_code == 502
    assert response.headers["content-type"] == "application/json"


def test_picture_has_a_largest_size(
    client: TestClient, museum: Museum, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Reading stops there."""
    monkeypatch.setattr(source_client, "MAX_PICTURE_BYTES", 1_000)
    museum.answers[PICTURE_PATH] = picture()
    found = find_bedroom(client, museum)
    assert client.get(found["picture_url"]).status_code == 502
