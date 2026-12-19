"""Public API coverage for artwork metadata sidecars and embedded metadata."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest
from conftest import make_image
from fastapi.testclient import TestClient
from PIL import Image, TiffImagePlugin


def test_sidecar_scalars_override_exif_and_are_shared_by_stem(
    client: TestClient, art_root: Path
) -> None:
    """Same-stem sidecars override EXIF scalars for every matching image."""
    source = art_root / "Albums" / "Sunset_One.jpg"
    with Image.open(source) as image:
        exif = Image.Exif()
        exif[270] = "EXIF title"
        exif[315] = "EXIF artist"
        exif[36867] = "2020:01:02 03:04:05"
        image.save(source, exif=exif)
    make_image(art_root / "Albums" / "Sunset_One.png", (20, 40, 60))
    source.with_suffix(".json").write_text(
        '{"title": "Curated title", "artist": "Curated artist", "year": 2024}',
        encoding="utf-8",
    )

    response = client.post("/api/rescan")

    assert response.status_code == 200
    items = {
        item["relative_path"]: item for item in response.json()["items"]
    }
    for relative_path in ("Albums/Sunset_One.jpg", "Albums/Sunset_One.png"):
        assert items[relative_path]["title"] == "Curated title"
        assert items[relative_path]["artist"] == "Curated artist"
        assert items[relative_path]["year"] == 2024


def _iptc_dataset(record: int, dataset: int, value: bytes) -> bytes:
    return b"\x1c" + bytes([record, dataset]) + len(value).to_bytes(2, "big") + value


def test_iptc_precedes_exif_and_sidecar_precedes_iptc(
    client: TestClient, art_root: Path
) -> None:
    """IPTC overrides EXIF, and sidecar scalars override IPTC."""
    source = art_root / "Albums" / "Embedded.tiff"
    iptc = b"".join(
        (
            _iptc_dataset(2, 5, b"IPTC title"),
            _iptc_dataset(2, 80, b"IPTC artist"),
            _iptc_dataset(2, 55, b"2021:02:03"),
        )
    )
    exif = Image.Exif()
    exif[270] = "EXIF title"
    exif[315] = "EXIF artist"
    exif[36867] = "2020:01:02 03:04:05"
    Image.new("RGB", (32, 24)).save(
        source, exif=exif, tiffinfo={TiffImagePlugin.IPTC_NAA_CHUNK: iptc}
    )

    response = client.post("/api/rescan")
    item = next(
        item
        for item in response.json()["items"]
        if item["relative_path"] == "Albums/Embedded.tiff"
    )
    assert item["title"] == "IPTC title"
    assert item["artist"] == "IPTC artist"
    assert item["year"] == 2021

    source.with_suffix(".json").write_text(
        '{"title": "Sidecar title", "artist": "Sidecar artist", "year": 2024}',
        encoding="utf-8",
    )
    response = client.post("/api/rescan")
    item = next(
        item
        for item in response.json()["items"]
        if item["relative_path"] == "Albums/Embedded.tiff"
    )
    assert item["title"] == "Sidecar title"
    assert item["artist"] == "Sidecar artist"
    assert item["year"] == 2024


def test_sidecar_tags_and_collections_are_exposed_without_replacing_folder(
    client: TestClient, art_root: Path
) -> None:
    """Sidecar tags and collections are returned without replacing folder metadata."""
    source = art_root / "Albums" / "Sunset_One.jpg"
    source.with_suffix(".json").write_text(
        '{"tags": ["curated", "landscape"], "collections": ["Favorites"]}',
        encoding="utf-8",
    )

    response = client.post("/api/rescan")

    assert response.status_code == 200
    item = next(
        item
        for item in response.json()["items"]
        if item["relative_path"] == "Albums/Sunset_One.jpg"
    )
    assert item["tags"] == ["curated", "landscape"]
    assert item["collections"] == ["Favorites"]
    assert item["folder"] == "Albums"

    detail_response = client.get(f"/api/art/{item['id']}")
    assert detail_response.status_code == 200
    assert detail_response.json()["tags"] == ["curated", "landscape"]
    assert detail_response.json()["collections"] == ["Favorites"]


def test_empty_sidecar_values_fall_back_to_embedded_metadata(
    client: TestClient, art_root: Path
) -> None:
    """Blank scalars and empty arrays inherit the embedded metadata union."""
    source = art_root / "Albums" / "Embedded.tiff"
    iptc = b"".join(
        (
            _iptc_dataset(2, 5, b"IPTC title"),
            _iptc_dataset(2, 80, b"IPTC artist"),
            _iptc_dataset(2, 55, b"2021:02:03"),
            _iptc_dataset(2, 25, b"inherited-tag"),
        )
    )
    Image.new("RGB", (32, 24)).save(
        source,
        tiffinfo={
            TiffImagePlugin.IPTC_NAA_CHUNK: iptc,
            40094: "exif-tag;inherited-tag",
        },
    )
    source.with_suffix(".json").write_text(
        '{"title": "", "artist": "", "year": null, '
        '"tags": [], "collections": []}',
        encoding="utf-8",
    )

    response = client.post("/api/rescan")

    assert response.status_code == 200
    item = next(
        item
        for item in response.json()["items"]
        if item["relative_path"] == "Albums/Embedded.tiff"
    )
    assert item["title"] == "IPTC title"
    assert item["artist"] == "IPTC artist"
    assert item["year"] == 2021
    assert item["tags"] == ["inherited-tag", "exif-tag"]
    assert item["collections"] == []


@pytest.mark.parametrize(
    "sidecar",
    [
        "{not valid JSON",
        '{"title": 42, "artist": "Sidecar artist", "year": 2024}',
    ],
)
def test_invalid_sidecar_is_reported_and_ignored(
    client: TestClient,
    art_root: Path,
    caplog: pytest.LogCaptureFixture,
    sidecar: str,
) -> None:
    """Invalid sidecars are logged and ignored while valid images still scan."""
    source = art_root / "Albums" / "Sunset_One.jpg"
    with Image.open(source) as image:
        exif = Image.Exif()
        exif[270] = "EXIF title"
        exif[315] = "EXIF artist"
        exif[36867] = "2020:01:02 03:04:05"
        image.save(source, exif=exif)
    source.with_suffix(".json").write_text(sidecar, encoding="utf-8")
    (art_root / "Albums" / "Nested" / "Blue-Ray.json").write_text(
        '{"title": "Valid sidecar"}', encoding="utf-8"
    )

    with caplog.at_level(logging.WARNING):
        response = client.post("/api/rescan")

    assert response.status_code == 200
    item = next(
        item
        for item in response.json()["items"]
        if item["relative_path"] == "Albums/Sunset_One.jpg"
    )
    assert item["title"] == "EXIF title"
    assert item["artist"] == "EXIF artist"
    assert item["year"] == 2020
    valid_item = next(
        item
        for item in response.json()["items"]
        if item["relative_path"] == "Albums/Nested/Blue-Ray.png"
    )
    assert valid_item["title"] == "Valid sidecar"
    assert "Sunset_One.json" in caplog.text
    assert "Ignoring sidecar" in caplog.text


def test_exif_keywords_are_inherited_and_nonempty_sidecar_tags_replace_them(
    client: TestClient, art_root: Path
) -> None:
    """Embedded keywords are inherited and replaced by nonempty sidecar tags."""
    source = art_root / "Albums" / "Sunset_One.jpg"
    with Image.open(source) as image:
        exif = Image.Exif()
        exif[40094] = "one;two".encode("utf-16-le")
        image.save(source, exif=exif)
    sidecar = source.with_suffix(".json")
    sidecar.write_text('{"tags": []}', encoding="utf-8")

    response = client.post("/api/rescan")
    item = next(
        item
        for item in response.json()["items"]
        if item["relative_path"] == "Albums/Sunset_One.jpg"
    )
    assert item["tags"] == ["one", "two"]

    sidecar.write_text('{"tags": ["curated"]}', encoding="utf-8")
    response = client.post("/api/rescan")
    item = next(
        item
        for item in response.json()["items"]
        if item["relative_path"] == "Albums/Sunset_One.jpg"
    )
    assert item["tags"] == ["curated"]


def test_filename_fallback_does_not_invent_artist_or_year(
    client: TestClient,
) -> None:
    """Filename fallback does not invent artist, year, tags, or collections."""
    response = client.post("/api/rescan")

    assert response.status_code == 200
    items = {item["relative_path"]: item for item in response.json()["items"]}
    nested = items["Albums/Nested/Blue-Ray.png"]
    assert nested["title"] == "Blue Ray"
    assert nested["artist"] is None
    assert nested["year"] is None
    assert nested["tags"] == []
    assert nested["collections"] == []


def test_unreadable_image_metadata_is_reported_and_image_remains_cataloged(
    client: TestClient, art_root: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Unreadable embedded metadata is visible without blocking the scan."""
    broken = art_root / "Albums" / "Broken.jpg"
    broken.write_bytes(b"not an image")

    with caplog.at_level(logging.WARNING):
        response = client.post("/api/rescan")

    assert response.status_code == 200
    item = next(
        item
        for item in response.json()["items"]
        if item["relative_path"] == "Albums/Broken.jpg"
    )
    assert item["title"] == "Broken"
    assert "Broken.jpg" in caplog.text
