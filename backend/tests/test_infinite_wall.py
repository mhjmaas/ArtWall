"""Public API coverage for infinite artwork wall ordering and cursors."""

from __future__ import annotations

import base64
from pathlib import Path

from conftest import make_image
from fastapi.testclient import TestClient


def test_active_results_use_natural_case_insensitive_path_order(
    client: TestClient, art_root: Path
) -> None:
    """Natural path ordering compares numeric runs and ignores case."""
    for relative_path in (
        "Natural/Folder10/Ten.png",
        "Natural/Folder2/Two.png",
        "Natural/Piece_10.png",
        "Natural/Piece_2.png",
        "Natural/piece_1.png",
    ):
        make_image(art_root / relative_path, (20, 40, 60))
    assert client.post("/api/rescan").status_code == 200

    response = client.get("/api/art", params={"folder": "Natural", "limit": 100})

    assert response.status_code == 200
    assert [item["relative_path"] for item in response.json()["items"]] == [
        "Natural/Folder2/Two.png",
        "Natural/Folder10/Ten.png",
        "Natural/piece_1.png",
        "Natural/Piece_2.png",
        "Natural/Piece_10.png",
    ]


def test_keyset_batches_are_bounded_and_do_not_repeat_results(
    client: TestClient, art_root: Path
) -> None:
    """Cursor batches contain 48 unique results and end without a cursor."""
    for index in range(105):
        make_image(
            art_root / "Keyset" / f"Piece_{index:03d}.png",
            (index, 40, 60),
        )
    assert client.post("/api/rescan").status_code == 200

    first = client.get("/api/art", params={"folder": "Keyset"}).json()
    assert len(first["items"]) == 48
    assert first["total"] == 105
    assert first["next_offset"] is None
    assert first["next_cursor"]

    second = client.get(
        "/api/art",
        params={"folder": "Keyset", "after": first["next_cursor"]},
    ).json()
    third = client.get(
        "/api/art",
        params={"folder": "Keyset", "after": second["next_cursor"]},
    ).json()

    assert [len(page["items"]) for page in (first, second, third)] == [48, 48, 9]
    assert all(page["has_more"] for page in (first, second))
    assert third["has_more"] is False
    assert third["next_cursor"] is None
    items = [item for page in (first, second, third) for item in page["items"]]
    assert len({item["id"] for item in items}) == 105
    assert [item["relative_path"] for item in items] == [
        f"Keyset/Piece_{index:03d}.png" for index in range(105)
    ]


def test_keyset_accepts_raw_artwork_id_and_rejects_invalid_cursor(
    client: TestClient,
) -> None:
    """Raw IDs and opaque cursors identify the same next batch."""
    first = client.get("/api/art", params={"limit": 1}).json()
    by_cursor = client.get(
        "/api/art", params={"limit": 1, "after": first["next_cursor"]}
    ).json()
    by_id = client.get(
        "/api/art", params={"limit": 1, "after": first["items"][0]["id"]}
    ).json()

    assert [item["id"] for item in by_id["items"]] == [
        item["id"] for item in by_cursor["items"]
    ]
    assert client.get("/api/art", params={"after": "not-a-cursor"}).status_code == 422
    assert (
        client.get(
            "/api/art",
            params={"offset": 0, "after": first["next_cursor"]},
        ).status_code
        == 422
    )


def test_natural_order_ties_use_artwork_id(
    client: TestClient, art_root: Path
) -> None:
    """Naturally equivalent paths are ordered by their public Artwork IDs."""
    make_image(art_root / "Tie" / "Piece_2.png", (10, 20, 30))
    make_image(art_root / "Tie" / "Piece_02.png", (10, 20, 30))
    assert client.post("/api/rescan").status_code == 200

    response = client.get("/api/art", params={"folder": "Tie"})

    items = response.json()["items"]
    assert {item["relative_path"] for item in items} == {
        "Tie/Piece_2.png",
        "Tie/Piece_02.png",
    }
    assert [item["id"] for item in items] == sorted(item["id"] for item in items)


def test_keyset_rejects_malformed_structured_cursors(
    client: TestClient,
) -> None:
    """Malformed and out-of-range cursor payloads produce client errors."""
    payloads = (
        b"not json",
        b"{}",
        b"[]",
        b'{"order":"bad","id":"artwork"}',
        b'{"order":9223372036854775808,"id":"artwork"}',
    )
    for payload in payloads:
        cursor = base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
        response = client.get("/api/art", params={"after": cursor})
        assert response.status_code == 422


def test_keyset_anchor_survives_rescan_before_anchor(
    client: TestClient, art_root: Path
) -> None:
    """A rescan before the anchor cannot skip the next artwork."""
    for index in range(5):
        make_image(art_root / "Keyset" / f"Piece_{index:03d}.png", (index, 20, 30))
    assert client.post("/api/rescan").status_code == 200
    first = client.get("/api/art", params={"folder": "Keyset", "limit": 2}).json()

    (art_root / "Keyset" / "Piece_000.png").unlink()
    assert client.post("/api/rescan").status_code == 200
    second = client.get(
        "/api/art",
        params={"folder": "Keyset", "limit": 2, "after": first["next_cursor"]},
    ).json()

    assert [item["relative_path"] for item in second["items"]] == [
        "Keyset/Piece_002.png",
        "Keyset/Piece_003.png",
    ]
