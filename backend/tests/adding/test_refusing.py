"""What Artwall does not take as a picture to add, and that nothing of it stays."""

from __future__ import annotations

import shutil
import zlib
from collections.abc import Iterator
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from artwall.adding import waiting
from artwall.core.config import Settings
from support.client import ClientFactory
from support.files import file_snapshot, make_image
from support.pictures_to_add import (
    ADDRESS,
    picture,
    refused,
    send,
    sent,
    take_art_away,
    waiting_files,
)

MB = 1_000_000


def box(*brands: bytes) -> bytes:
    """Return the start of a file as phones save it."""
    content = b"ftyp" + brands[0] + bytes(4) + b"".join(brands[1:])
    return (len(content) + 4).to_bytes(4) + content + bytes(400)


def png_of(width: int, height: int) -> bytes:
    """Return the start of a PNG that says it has this many pixels."""

    def chunk(name: bytes, data: bytes) -> bytes:
        checked = name + data
        return len(data).to_bytes(4) + checked + zlib.crc32(checked).to_bytes(4)

    header = width.to_bytes(4) + height.to_bytes(4) + bytes([1, 0, 0, 0, 0])
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(bytes(100)))
        + chunk(b"IEND", b"")
    )


@pytest.mark.parametrize(
    ("content", "name"),
    [
        (box(b"heic", b"mif1", b"heic"), "HEIC"),
        (box(b"mif1", b"mif1", b"heic"), "HEIC"),
        (box(b"avif", b"mif1", b"miaf"), "AVIF"),
        (box(b"mif1", b"mif1", b"avif"), "AVIF"),
    ],
)
def test_formats_of_phones_say_what_to_do(
    client: TestClient, settings: Settings, content: bytes, name: str
) -> None:
    answer = send(client, content, "IMG_4130.jpg")
    assert answer.status_code == 415
    assert refused(answer) == {
        "kind": "format",
        "title": f"Artwall cannot read {name}",
        "advice": "Save the picture as JPEG first, and choose it again.",
        "note": "",
    }
    assert waiting_files(settings) == []


def test_an_avif_that_pillow_reads_is_refused(client: TestClient) -> None:
    content = BytesIO()
    Image.new("RGB", (60, 40)).save(content, "AVIF")
    assert refused(send(client, content.getvalue()))["title"].endswith("AVIF")


@pytest.mark.parametrize(
    "content",
    [
        b"<svg xmlns='http://www.w3.org/2000/svg'/>",
        b"Not a picture",
        b"",
        box(b"isom", b"mp42"),
        b"P6 1 1 255 abc",
    ],
)
def test_what_is_no_picture_is_refused(
    client: TestClient, settings: Settings, content: bytes
) -> None:
    detail = refused(send(client, content, "Harbor.jpg"))
    assert detail["kind"] == "format"
    assert detail["title"] == "Artwall cannot read this file"
    assert detail["advice"] == "Choose a JPEG, PNG, WebP, TIFF, GIF, or BMP."
    assert waiting_files(settings) == []


@pytest.mark.parametrize("format", ["BMP", "GIF", "JPEG", "PNG", "TIFF", "WEBP"])
@pytest.mark.parametrize("share", [0.02, 0.5, 0.95])
def test_a_picture_that_is_cut_off_is_refused(
    client: TestClient, settings: Settings, format: str, share: float
) -> None:
    whole = picture(format)
    answer = send(client, whole[: int(len(whole) * share)])
    assert answer.status_code == 422
    detail = refused(answer)
    assert detail["kind"] == "damaged"
    assert detail["title"] == "This picture cannot be read"
    assert detail["advice"] == "The file may be damaged."
    assert waiting_files(settings) == []


@pytest.mark.parametrize("format", ["GIF", "PNG", "TIFF", "WEBP"])
def test_later_images_that_are_cut_off_are_refused(
    client: TestClient, settings: Settings, format: str
) -> None:
    images = [Image.effect_noise((90, 60), 20 + at).convert("RGB") for at in range(6)]
    content = BytesIO()
    images[0].save(content, format, save_all=True, append_images=images[1:])
    whole = content.getvalue()
    sent(client, whole)
    before = len(waiting_files(settings))
    assert refused(send(client, whole[: len(whole) * 6 // 10]))["kind"] == "damaged"
    assert len(waiting_files(settings)) == before


def test_a_file_that_says_that_it_is_too_large_is_not_received(
    client: TestClient, settings: Settings
) -> None:
    def never() -> Iterator[bytes]:
        raise AssertionError("The file was read")
        yield b""

    answer = client.post(
        "/api/pictures-to-add?name=Harbor.jpg",
        content=never(),
        headers={"Content-Length": str(240 * MB)},
    )
    assert answer.status_code == 413
    detail = refused(answer)
    assert detail["kind"] == "too-large"
    assert detail["title"] == "This file has 240 MB"
    assert detail["advice"] == "Artwall takes up to 200 MB."
    assert waiting_files(settings) == []


def test_a_file_is_counted_while_it_arrives(
    client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(waiting, "MAX_BYTES", 3 * MB)
    answer = send(client, (bytes(MB) for _ in range(4)))
    assert "content-length" not in answer.request.headers
    detail = refused(answer)
    assert detail["kind"] == "too-large"
    assert detail["title"] == "This file has more than 200 MB"
    assert detail["advice"] == "Artwall takes up to 200 MB."
    assert waiting_files(settings) == []


@pytest.mark.parametrize(
    ("size", "megapixels"), [((15000, 14000), 210), ((17001, 10000), 171)]
)
def test_too_many_pixels_are_told_before_reading_them(
    client: TestClient, settings: Settings, size: tuple[int, int], megapixels: int
) -> None:
    answer = send(client, png_of(*size))
    assert answer.status_code == 413
    detail = refused(answer)
    assert detail["kind"] == "too-many-pixels"
    assert detail["title"] == f"This picture has {megapixels} megapixels"
    assert detail["advice"] == "Artwall takes up to 170."
    assert waiting_files(settings) == []


def test_170_megapixels_are_taken(client: TestClient) -> None:
    content = BytesIO()
    Image.new("1", (17000, 10000)).save(content, "PNG")
    assert sent(client, content.getvalue())["width"] == 17000


class Disk:
    """The disk with the data directory."""

    def __init__(self, free: int) -> None:
        self.free = free

    def free_bytes(self, folder: Path) -> int:
        """Return what is free, without what was written since."""
        written = sum(one.stat().st_size for one in folder.rglob("*") if one.is_file())
        return self.free - written


@pytest.fixture
def disk(monkeypatch: pytest.MonkeyPatch) -> Disk:
    disk = Disk(free=501 * MB)
    monkeypatch.setattr(waiting, "free_bytes", disk.free_bytes)
    return disk


@pytest.mark.parametrize("told", [True, False])
def test_500_mb_stay_free(
    client: TestClient, settings: Settings, disk: Disk, told: bool
) -> None:
    content = BytesIO()
    Image.new("RGB", (1200, 1200)).save(content, "BMP")  # 4.3 MB
    file = content.getvalue()
    parts = (file[at : at + 65536] for at in range(0, len(file), 65536))
    answer = send(client, file if told else parts)
    assert answer.status_code == 507
    assert refused(answer) == {
        "kind": "disk-full",
        "title": "Artwall’s own disk is almost full",
        "advice": "Make room on the disk where Artwall keeps its catalog, and try "
        "again.",
        "note": "Artwall takes no picture when less than 500 MB would stay free.",
    }
    assert waiting_files(settings) == []

    disk.free = 510 * MB
    sent(client, file)


def test_a_picture_is_refused_at_once_while_all_art_is_away(
    client: TestClient, settings: Settings
) -> None:
    take_art_away(client, settings)
    before = file_snapshot(settings.art_root)
    answer = send(client, picture())
    assert answer.status_code == 409
    assert refused(answer) == {
        "kind": "art-folder-empty",
        "title": "Your art folder is empty now",
        "advice": "Artwall knows the art that hung here, and finds none of it. Check"
        " that the drive with your art is connected, and try again.",
        "note": "Until then it adds nothing, so that your picture does not end up in"
        " the wrong place.",
    }
    assert waiting_files(settings) == []
    assert file_snapshot(settings.art_root) == before
    make_image(settings.art_root / "Albums" / "Dawn.jpg", (205, 120, 90))
    sent(client, picture())


def test_the_first_picture_of_all_is_taken(
    client_factory: ClientFactory, settings: Settings
) -> None:
    shutil.rmtree(settings.art_root)
    settings.art_root.mkdir()
    with client_factory() as client:
        sent(client, picture())


def test_a_picture_that_is_gone_is_told_by_artwall_itself(client: TestClient) -> None:
    """Something in between can answer with status 404 too."""
    gone = f"{ADDRESS}/{'0' * 32}"
    for answer in (
        client.get(f"{gone}/preview"),
        client.get(f"{gone}/name"),
        client.post(f"{gone}/save", json={"folder": "Albums"}),
    ):
        assert answer.status_code == 404
        assert refused(answer)["kind"] == "picture-gone"


def test_an_art_root_behind_a_link_has_its_art(
    client_factory: ClientFactory, settings: Settings
) -> None:
    real = settings.art_root.with_name("drive")
    settings.art_root.rename(real)
    settings.art_root.symlink_to(real)
    with client_factory() as client:
        assert client.get("/api/art").json()["total"] == 3
        sent(client, picture())
