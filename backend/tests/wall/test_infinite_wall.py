"""Public API coverage for infinite artwork wall ordering and batches."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from support.files import make_image


def test_active_results_use_natural_case_insensitive_order(
    client: TestClient, art_root: Path
) -> None:
    """Numeric runs count as numbers, and a folder's artworks precede subfolders."""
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
        "Natural/piece_1.png",
        "Natural/Piece_2.png",
        "Natural/Piece_10.png",
        "Natural/Folder2/Two.png",
        "Natural/Folder10/Ten.png",
    ]


def test_batches_are_bounded_and_do_not_repeat_results(
    client: TestClient, art_root: Path
) -> None:
    """Batches contain 48 unique results and continue after an artwork."""
    for index in range(105):
        make_image(
            art_root / "Keyset" / f"Piece_{index:03d}.png",
            (index, 40, 60),
        )
    assert client.post("/api/rescan").status_code == 200

    first = client.get("/api/art", params={"folder": "Keyset"}).json()
    assert len(first["items"]) == 48
    assert first["total"] == 105

    second = client.get(
        "/api/art",
        params={"folder": "Keyset", "after": first["items"][-1]["id"]},
    ).json()
    third = client.get(
        "/api/art",
        params={"folder": "Keyset", "after": second["items"][-1]["id"]},
    ).json()

    assert [len(page["items"]) for page in (first, second, third)] == [48, 48, 9]
    items = [item for page in (first, second, third) for item in page["items"]]
    assert len({item["id"] for item in items}) == 105
    assert [item["relative_path"] for item in items] == [
        f"Keyset/Piece_{index:03d}.png" for index in range(105)
    ]


def test_batch_position_must_be_valid(client: TestClient) -> None:
    """Only a cataloged artwork can be continued after, and not with an offset."""
    known = client.get("/api/art", params={"limit": 1}).json()["items"][0]["id"]

    for params in ({"after": "unknown"}, {"after": ""}, {"offset": 0, "after": known}):
        assert client.get("/api/art", params=params).status_code == 422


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


def test_continuing_survives_rescan_before_anchor(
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
        params={"folder": "Keyset", "limit": 2, "after": first["items"][-1]["id"]},
    ).json()

    assert [item["relative_path"] for item in second["items"]] == [
        "Keyset/Piece_002.png",
        "Keyset/Piece_003.png",
    ]
