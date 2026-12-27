"""HTTP coverage for permanent artwork deletion."""

from __future__ import annotations

from pathlib import Path

import pytest

from artwall.deleting import filesystem as deleting_filesystem
from support.client import ClientFactory


def test_delete_artwork_removes_the_file_and_catalog_entry(
    client_factory: ClientFactory, art_root: Path
) -> None:
    image = art_root / "Albums" / "Sunset_One.jpg"
    sidecar = image.with_suffix(".json")
    sidecar.write_text('{"title":"Mine"}', encoding="utf-8")
    with client_factory() as client:
        artwork = next(
            one
            for one in client.get("/api/art").json()["items"]
            if one["relative_path"] == "Albums/Sunset_One.jpg"
        )
        detail = client.get(f"/api/art/{artwork['id']}").json()

        response = client.request(
            "DELETE",
            f"/api/art/{artwork['id']}",
            json={
                "sha256": detail["sha256"],
                "places": [place["relative_path"] for place in detail["places"]],
            },
        )

        assert response.status_code == 204, response.text
        assert not image.exists()
        assert not sidecar.exists()
        assert client.get(f"/api/art/{artwork['id']}").status_code == 404
        assert client.get("/api/art").json()["works"] == 2


def test_delete_filesystem_failure_returns_a_conflict(
    client_factory: ClientFactory,
    art_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with client_factory() as client:
        artwork = next(
            one
            for one in client.get("/api/art").json()["items"]
            if one["relative_path"] == "Albums/Sunset_One.jpg"
        )
        detail = client.get(f"/api/art/{artwork['id']}").json()

        def refuse(source: object, target: object) -> None:
            raise PermissionError("read-only art root")

        monkeypatch.setattr(deleting_filesystem.os, "replace", refuse)
        response = client.request(
            "DELETE",
            f"/api/art/{artwork['id']}",
            json={
                "sha256": detail["sha256"],
                "places": [place["relative_path"] for place in detail["places"]],
            },
        )

        assert response.status_code == 409, response.text
        assert response.json()["detail"] == {"code": "files-not-deleted", "values": {}}
        assert (art_root / "Albums" / "Sunset_One.jpg").exists()


def test_delete_unknown_artwork_returns_not_found(
    client_factory: ClientFactory,
) -> None:
    with client_factory() as client:
        response = client.request(
            "DELETE",
            f"/api/art/sha256:{'0' * 64}",
            json={"sha256": "0" * 64, "places": ["Missing.jpg"]},
        )

        assert response.status_code == 404


def test_delete_with_a_stale_place_set_returns_conflict(
    client_factory: ClientFactory, art_root: Path
) -> None:
    with client_factory() as client:
        artwork = next(
            one
            for one in client.get("/api/art").json()["items"]
            if one["relative_path"] == "Albums/Sunset_One.jpg"
        )
        detail = client.get(f"/api/art/{artwork['id']}").json()
        response = client.request(
            "DELETE",
            f"/api/art/{artwork['id']}",
            json={"sha256": detail["sha256"], "places": ["Wrong.jpg"]},
        )

        assert response.status_code == 409
        assert (art_root / "Albums" / "Sunset_One.jpg").exists()


def test_delete_rejects_a_malformed_expectation(client_factory: ClientFactory) -> None:
    with client_factory() as client:
        artwork = client.get("/api/art").json()["items"][0]
        response = client.request(
            "DELETE",
            f"/api/art/{artwork['id']}",
            json={"sha256": "not-a-hash", "places": []},
        )

        assert response.status_code == 422
