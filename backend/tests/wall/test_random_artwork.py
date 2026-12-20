"""Public API coverage for choosing a random artwork of the Active result set."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.client import rescan
from support.files import make_image, put_in


def choose(client: TestClient, **filters: str | list[str]) -> Any:
    """Ask for a random artwork among those that match the filters."""
    response = client.get("/api/art/random", params=filters)
    assert response.status_code == 200
    return response.json()


def choose_often(
    client: TestClient, times: int, **filters: str | list[str]
) -> Counter[str]:
    """Count how often each title is chosen."""
    return Counter(
        choose(client, **filters)["artwork"]["title"] for _ in range(times)
    )


def test_every_match_is_as_likely(client: TestClient, art_root: Path) -> None:
    """Neither the size of a folder nor a collection makes an artwork more likely."""
    make_image(art_root / "Alone" / "Fair_0.png", (0, 1, 2))
    for index in range(1, 6):
        picture = art_root / "Together" / f"Fair_{index}.png"
        make_image(picture, (index, 1, 2))
        put_in(picture, "One", "Two")
    rescan(client)

    counts = choose_often(client, 600, q="fair")
    # Each is expected 100 times, with a standard deviation of 9. Chance alone gets
    # here once in hundreds of millions of runs, while weighing by folder or by
    # collection would choose one of these 300 times, or fewer than 55.
    assert set(counts) == {f"Fair {index}" for index in range(6)}
    assert min(counts.values()) > 45 and max(counts.values()) < 155


def test_no_match_chooses_nothing(client: TestClient) -> None:
    """An empty Active result set has nothing to choose from."""
    assert choose(client, q="nothing has these words") is None


def test_a_single_match_is_chosen_again(client: TestClient) -> None:
    """Leaving out the only match would leave nothing."""
    only = choose(client, q="sunset")["artwork"]
    assert only["title"] == "Sunset One"
    assert choose(client, q="sunset", leave_out=only["id"])["artwork"] == only


def test_the_artwork_left_out_is_not_chosen(client: TestClient) -> None:
    """With two matches they take turns, and with three it is one of the others."""
    for matching in ("", "s"):
        hung = client.get("/api/art", params={"q": matching}).json()["items"]
        titles = {artwork["title"] for artwork in hung}
        assert len(titles) == len(hung) >= 2
        for artwork in hung:
            chosen = choose_often(client, 60, q=matching, leave_out=artwork["id"])
            assert set(chosen) == titles - {artwork["title"]}


def test_an_artwork_outside_the_matches_leaves_nothing_out(
    client: TestClient,
) -> None:
    """One that the filters leave out, or that is gone, changes nothing."""
    blue = choose(client, q="blue")["artwork"]
    for left_out in (blue["id"], "gone"):
        chosen = choose_often(client, 60, q="s", folder="Albums", leave_out=left_out)
        assert len(chosen) == 2 + (left_out == "gone")


@pytest.mark.parametrize(
    "filters",
    [
        {},
        {"q": "piece 1"},
        {"folder": ["Numbered"]},
        {"favorite": "true"},
        {"collection": ["saved-search:Ones", "sidecar:Even"], "folder": "Numbered"},
    ],
)
def test_the_position_is_where_it_hangs(
    client: TestClient, art_root: Path, filters: dict[str, Any]
) -> None:
    """A choice is one of the matches, with its position, beyond the first batch."""
    for index in range(60):
        picture = art_root / "Numbered" / f"Piece_{index}.png"
        make_image(picture, (index, 40, 60))
        if index % 2 == 0:
            put_in(picture, "Even")
    for artwork in rescan(client)["items"][::3]:
        client.put(f"/api/art/{artwork['id']}/favorite", json={"favorite": True})
    client.post("/api/saved-searches", json={"name": "Ones", "query": "piece_1"})

    left_out = client.get("/api/art", params=filters).json()["items"][4]["id"]
    for _ in range(20):
        choice = choose(client, leave_out=left_out, **filters)
        page = client.get(
            "/api/art", params={**filters, "offset": choice["position"], "limit": 1}
        ).json()
        assert page["items"] == [choice["artwork"]]


def test_unknown_collection_source_is_refused(client: TestClient) -> None:
    """A filter that makes no sense is an error, and not an empty result."""
    refused = client.get("/api/art/random", params={"collection": "nowhere:Blue"})
    assert refused.status_code == 422
