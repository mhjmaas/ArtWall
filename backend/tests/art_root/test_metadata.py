"""Public API coverage for artwork metadata sidecars and embedded metadata."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image, TiffImagePlugin

from artwall.art_root import unfinished
from artwall.core.config import Settings
from support.client import ClientFactory, rescan, wait_for_art
from support.files import make_huge_picture, make_image


def test_sidecar_scalars_override_exif_and_are_shared_by_stem(
    settings: Settings, art_root: Path, client_factory: ClientFactory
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

    with client_factory() as client:
        page = rescan(client)
    items = {item["relative_path"]: item for item in page["items"]}
    for relative_path in ("Albums/Sunset_One.jpg", "Albums/Sunset_One.png"):
        assert items[relative_path]["title"] == "Curated title"
        assert items[relative_path]["artist"] == "Curated artist"
        assert items[relative_path]["year"] == 2024


def _iptc_dataset(record: int, dataset: int, value: bytes) -> bytes:
    return b"\x1c" + bytes([record, dataset]) + len(value).to_bytes(2, "big") + value


def _write_embedded_metadata(path: Path) -> None:
    iptc = b"".join(
        (
            _iptc_dataset(2, 5, b"IPTC title"),
            _iptc_dataset(2, 80, b"IPTC artist"),
            _iptc_dataset(2, 55, b"2021:02:03"),
            _iptc_dataset(2, 25, b"inherited-tag"),
        )
    )
    exif = Image.Exif()
    exif[270] = "EXIF title"
    exif[315] = "EXIF artist"
    exif[36867] = "2020:01:02 03:04:05"
    Image.new("RGB", (32, 24)).save(
        path,
        exif=exif,
        tiffinfo={
            TiffImagePlugin.IPTC_NAA_CHUNK: iptc,
            40094: "exif-tag;inherited-tag",
        },
    )


def test_iptc_precedes_exif_and_sidecar_precedes_iptc(
    settings: Settings, art_root: Path, client_factory: ClientFactory
) -> None:
    """IPTC overrides EXIF, and a first-import sidecar overrides IPTC."""
    source = art_root / "Albums" / "Embedded.tiff"
    _write_embedded_metadata(source)
    sidecar_source = art_root / "Albums" / "Sidecar.tiff"
    # Another file, because identical ones are one artwork.
    sidecar_source.write_bytes(source.read_bytes() + b"\0")
    sidecar_source.with_suffix(".json").write_text(
        '{"title": "Sidecar title", "artist": "Sidecar artist", "year": 2024}',
        encoding="utf-8",
    )

    with client_factory() as client:
        items = client.get("/api/art").json()["items"]

    embedded = next(
        item for item in items if item["relative_path"] == "Albums/Embedded.tiff"
    )
    sidecar = next(
        item for item in items if item["relative_path"] == "Albums/Sidecar.tiff"
    )
    assert embedded["title"] == "IPTC title"
    assert embedded["artist"] == "IPTC artist"
    assert embedded["year"] == 2021
    assert sidecar["title"] == "Sidecar title"
    assert sidecar["artist"] == "Sidecar artist"
    assert sidecar["year"] == 2024


def test_sidecar_tags_and_collections_are_exposed_without_replacing_folder(
    settings: Settings, art_root: Path, client_factory: ClientFactory
) -> None:
    """Sidecar tags and collections are exposed without replacing folder metadata."""
    source = art_root / "Albums" / "Sunset_One.jpg"
    source.with_suffix(".json").write_text(
        '{"tags": ["curated", "landscape"], "collections": ["Favorites"]}',
        encoding="utf-8",
    )

    with client_factory() as client:
        page = rescan(client)
        item = next(
            item
            for item in page["items"]
            if item["relative_path"] == "Albums/Sunset_One.jpg"
        )
        detail_response = client.get(f"/api/art/{item['id']}")

    assert item["tags"] == ["curated", "landscape"]
    assert item["collections"] == ["Favorites"]
    assert item["folder"] == "Albums"
    assert detail_response.status_code == 200
    assert detail_response.json()["tags"] == ["curated", "landscape"]
    assert detail_response.json()["collections"] == ["Favorites"]


def test_empty_sidecar_values_fall_back_to_embedded_metadata(
    settings: Settings, art_root: Path, client_factory: ClientFactory
) -> None:
    """Blank scalars and empty arrays inherit the embedded metadata union."""
    source = art_root / "Albums" / "Embedded.tiff"
    _write_embedded_metadata(source)
    source.with_suffix(".json").write_text(
        '{"title": "", "artist": "", "year": null, "tags": [], "collections": []}',
        encoding="utf-8",
    )

    with client_factory() as client:
        page = rescan(client)

    item = next(
        item
        for item in page["items"]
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
        pytest.param("[" * 200_000, id="nested too deeply"),
    ],
)
def test_invalid_sidecar_is_reported_and_ignored(
    settings: Settings,
    art_root: Path,
    caplog: pytest.LogCaptureFixture,
    client_factory: ClientFactory,
    sidecar: str,
) -> None:
    """Invalid sidecars are reported and ignored during first import."""
    source = art_root / "Albums" / "Sunset_One.jpg"
    with Image.open(source) as image:
        exif = Image.Exif()
        exif[270] = "EXIF title"
        exif[315] = "EXIF artist"
        exif[36867] = "2020:01:02 03:04:05"
        image.save(source, exif=exif)
    source.with_suffix(".json").write_text(sidecar, encoding="utf-8")
    valid_sidecar = art_root / "Albums" / "Nested" / "Blue-Ray.json"
    valid_sidecar.write_text('{"title": "Valid sidecar"}', encoding="utf-8")
    caplog.clear()

    with caplog.at_level(logging.WARNING), client_factory() as client:
        response = client.get("/api/art")

    assert response.status_code == 200
    items = response.json()["items"]
    item = next(
        item for item in items if item["relative_path"] == "Albums/Sunset_One.jpg"
    )
    valid_item = next(
        item for item in items if item["relative_path"] == "Albums/Nested/Blue-Ray.png"
    )
    assert item["title"] == "EXIF title"
    assert item["artist"] == "EXIF artist"
    assert item["year"] == 2020
    assert valid_item["title"] == "Valid sidecar"
    assert "Sunset_One.json" in caplog.text
    assert "Ignoring sidecar" in caplog.text


def test_exif_keywords_are_inherited_and_nonempty_sidecar_tags_replace_them(
    settings: Settings, art_root: Path, client_factory: ClientFactory
) -> None:
    """First-import empty tags inherit keywords; nonempty tags replace them."""
    inherited = art_root / "Albums" / "Inherited.tiff"
    with Image.open(art_root / "Albums" / "Sunset_One.jpg") as image:
        exif = Image.Exif()
        exif[40094] = "one;two".encode("utf-16-le")
        image.save(inherited, exif=exif)
    curated = art_root / "Albums" / "Curated.tiff"
    # Another file, because identical ones are one artwork.
    curated.write_bytes(inherited.read_bytes() + b"\0")
    inherited.with_suffix(".json").write_text('{"tags": []}', encoding="utf-8")
    curated.with_suffix(".json").write_text('{"tags": ["curated"]}', encoding="utf-8")

    with client_factory() as client:
        items = client.get("/api/art").json()["items"]

    inherited_item = next(
        item for item in items if item["relative_path"] == "Albums/Inherited.tiff"
    )
    curated_item = next(
        item for item in items if item["relative_path"] == "Albums/Curated.tiff"
    )
    assert inherited_item["tags"] == ["one", "two"]
    assert curated_item["tags"] == ["curated"]


def test_filename_fallback_does_not_invent_artist_or_year(
    client: TestClient,
) -> None:
    """Filename fallback does not invent artist, year, tags, or collections."""
    page = rescan(client)
    items = {item["relative_path"]: item for item in page["items"]}
    nested = items["Albums/Nested/Blue-Ray.png"]
    assert nested["title"] == "Blue Ray"
    assert nested["artist"] is None
    assert nested["year"] is None
    assert nested["tags"] == []
    assert nested["collections"] == []


def test_unreadable_image_metadata_is_reported_and_image_remains_cataloged(
    client: TestClient,
    art_root: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Unreadable embedded metadata is visible without dropping the image."""
    broken = art_root / "Albums" / "Broken.jpg"
    monkeypatch.setattr(unfinished, "GIVE_UP_AFTER_SECONDS", 0)

    with caplog.at_level(logging.WARNING):
        broken.write_bytes(b"not an image")
        page = wait_for_art(client, lambda page: page["total"] == 4)

    item = next(
        item
        for item in page["items"]
        if item["relative_path"] == "Albums/Broken.jpg"
    )
    assert item["title"] == "Broken"
    assert "Broken.jpg" in caplog.text


def test_a_picture_too_large_to_open_is_reported_and_keeps_no_art_away(
    client: TestClient, art_root: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Pillow refuses it with an error of its own, which must not end the scan."""
    make_huge_picture(art_root / "Albums" / "Huge.png")
    make_image(art_root / "Albums" / "New.png", (20, 40, 60))

    with caplog.at_level(logging.WARNING):
        page = rescan(client)

    items = {item["relative_path"]: item for item in page["items"]}
    assert page["total"] == 5
    assert "Albums/New.png" in items
    huge = items["Albums/Huge.png"]
    assert huge["title"] == "Huge"
    assert (huge["width"], huge["height"]) == (None, None)
    assert "Huge.png" in caplog.text
