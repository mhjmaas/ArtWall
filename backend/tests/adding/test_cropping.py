"""Cropping a picture while adding it: which part is cut, and the file that it becomes."""

from __future__ import annotations

import errno
from io import BytesIO
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import ExifTags, Image

from artwall.core.config import Settings
from support.client import rescan
from support.crops import SRGB, WHOLE, as_file, color_at, crop_of
from support.files import file_snapshot
from support.pictures_to_add import (
    ADDRESS,
    cropped,
    in_quarters,
    name_for,
    picture,
    save,
    saved,
    sent,
    waiting_files,
)


def in_bands(size: tuple[int, int]) -> Image.Image:
    """Return a picture with red above green above blue, each a third of it."""
    width, height = size
    image = Image.new("RGB", size, "blue")
    image.paste("red", (0, 0, width, height // 3))
    image.paste("green", (0, height // 3, width, 2 * height // 3))
    return image


def test_the_widest_crop_of_a_phone_photo(
    client: TestClient, settings: Settings
) -> None:
    id = sent(client, as_file(in_bands((3024, 4032)), "JPEG"), "Harbor.jpg")["id"]
    part = {"left": 0, "top": 0, "width": 1, "height": 1701 / 4032}
    work = saved(client, id, crop=part)["artwork"]
    assert (work["width"], work["height"]) == (3024, 1701)
    image = cropped(settings, work)
    assert (image.format, image.size) == ("JPEG", (3024, 1701))
    top, bottom = image.getpixel((1500, 1300)), image.getpixel((1500, 1400))
    assert top == pytest.approx((254, 0, 0), abs=3)
    assert bottom == pytest.approx((0, 128, 0), abs=3)


@pytest.mark.parametrize("format", ["JPEG", "PNG", "WEBP", "TIFF"])
@pytest.mark.parametrize("orientation", range(1, 9))
def test_the_part_is_one_of_the_upright_picture(
    client: TestClient, settings: Settings, format: str, orientation: int
) -> None:
    """The picture is seen as 60 by 40, with green at the top right and white below."""
    content = in_quarters(orientation, format)
    image = crop_of(
        client, settings, content, left=0.5, top=0.25, width=0.5, height=16.875 / 40
    )
    assert image.size == (16, 9)
    # From 37 to 53 across, and from 14 to 23 down.
    assert color_at(image, 0.5, 0.2) == pytest.approx((0, 128, 0), abs=60)
    assert min(color_at(image, 0.5, 0.95)) > 200
    assert not image.getexif()


def rows(size: tuple[int, int], down: bool) -> Image.Image:
    """Return a picture that gets lighter by one with each pixel, one way."""
    image = Image.new("L", size)
    image.putdata([(y if down else x) for y in range(size[1]) for x in range(size[0])])
    return image.convert("RGB")


@pytest.mark.parametrize(
    ("size", "part", "saved_size", "start"),
    [
        # What is over goes at both sides: 250 is 15 times 16, and 5 at each side.
        ((250, 200), (0, 0, 1, 140.625 / 200), (240, 135), 5),
        ((250, 200), (0.4, 0, 0.4, 56.25 / 200), (96, 54), 102),
        ((160, 90), (0, 0, 1, 1), (160, 90), 0),
        ((160, 90), (0.9, 0.9, 0.1, 0.1), (16, 9), 144),
    ],
)
def test_the_crop_is_the_largest_one_of_16_by_9_inside_what_was_chosen(
    client: TestClient,
    settings: Settings,
    size: tuple[int, int],
    part: tuple[float, ...],
    saved_size: tuple[int, int],
    start: int,
) -> None:
    chosen = dict(zip(("left", "top", "width", "height"), part, strict=True))
    image = crop_of(client, settings, as_file(rows(size, down=False)), **chosen)
    assert image.size == saved_size
    assert color_at(image, 0, 0.5)[0] == pytest.approx(start, abs=3)
    assert color_at(image, 0.999, 0.5)[0] == pytest.approx(
        start + saved_size[0] - 1, abs=3
    )


@pytest.mark.parametrize(
    "part",
    [
        {**WHOLE, "left": 0.1},
        {**WHOLE, "top": -0.1},
        {**WHOLE, "width": 1.2, "height": 1.2},
        {**WHOLE, "height": 0.8},
        {**WHOLE, "width": 0.8},
        {**WHOLE, "width": 0, "height": 0},
        {**WHOLE, "width": -1, "height": -1},
        # Less than 16 by 9 pixels.
        {**WHOLE, "width": 0.04, "height": 0.04},
        {**WHOLE, "left": "0"},
        {**WHOLE, "left": True},
        {**WHOLE, "left": None},
        {"left": 0, "top": 0, "width": 1},
        {**WHOLE, "angle": 3},
        [0, 0, 1, 1],
    ],
)
def test_a_part_that_cannot_be_is_refused(
    client: TestClient, settings: Settings, part: Any
) -> None:
    before = file_snapshot(settings.art_root)
    id = sent(client, picture("PNG", (320, 180)))["id"]
    assert save(client, id, crop=part).status_code == 422
    assert file_snapshot(settings.art_root) == before
    # The picture waits for a better one.
    assert saved(client, id, crop=WHOLE)["artwork"]["width"] == 320


@pytest.mark.parametrize("number", ["NaN", "Infinity", "-Infinity", "1e999"])
def test_a_number_that_is_none_is_refused(client: TestClient, number: str) -> None:
    id = sent(client, picture("PNG", (320, 180)))["id"]
    answer = client.post(
        f"{ADDRESS}/{id}/save",
        content=f'{{"folder": "Albums", "kind": "art", "crop": {{"left": {number},'
        ' "top": 0, "width": 1, "height": 1}}',
        headers={"Content-Type": "application/json"},
    )
    assert answer.status_code == 422


def test_a_picture_of_10_by_10_can_only_be_kept_whole(client: TestClient) -> None:
    id = sent(client, as_file(Image.new("RGB", (10, 10), "red")))["id"]
    answer = save(client, id, crop={**WHOLE, "height": 0.5625})
    assert answer.status_code == 422
    assert answer.json()["detail"]["kind"] == "crop-refused"
    assert saved(client, id)["artwork"]["width"] == 10


def test_only_the_color_profile_goes_along(
    client: TestClient, settings: Settings
) -> None:
    exif = Image.Exif()
    exif[270], exif[306] = "Our house", "2024:05:06 07:08:09"
    exif.get_ifd(ExifTags.IFD.GPSInfo)[ExifTags.GPS.GPSLatitude] = (52.0, 21.0, 0.0)
    exif.get_ifd(ExifTags.IFD.Exif)[ExifTags.Base.MakerNote] = picture("JPEG", (64, 36))
    content = picture(
        "JPEG",
        (320, 180),
        exif=exif,
        icc_profile=SRGB,
        comment=b"A secret",
        xmp=b"<x:xmpmeta>A secret</x:xmpmeta>",
        dpi=(300, 300),
    )
    # IPTC, as Photoshop writes it.
    iptc = b"Photoshop 3.0\x008BIM\x04\x04\0\0\0\0\0\x0d\x1c\x02\x78\0\x08A secret\0"
    segment = b"\xff\xed" + (len(iptc) + 2).to_bytes(2) + iptc
    content = content[:2] + segment + content[2:]
    id = sent(client, content, "IMG_4130.jpg")["id"]
    work = saved(client, id, crop=WHOLE)["artwork"]
    # What the picture told is in the catalog, and only there.
    assert work["title"] == "Our house"
    assert work["year"] is None
    image = cropped(settings, work)
    assert image.info["icc_profile"] == SRGB
    assert set(image.info) <= {
        *("icc_profile", "jfif", "jfif_version", "jfif_unit", "jfif_density")
    }
    data = (settings.art_root / work["relative_path"]).read_bytes()
    a_picture_starts = b"\xff\xd8\xff"
    assert content.count(a_picture_starts) == 2
    assert data.count(a_picture_starts) == 1
    for private in (b"secret", b"Exif", b"Our house", b"2024", b"Photoshop"):
        assert private not in data


def test_it_has_quality_95_and_all_of_its_color(
    client: TestClient, settings: Settings
) -> None:
    image = crop_of(client, settings, picture("PNG", (320, 180)), **WHOLE)
    expected = Image.open(
        BytesIO(as_file(Image.new("RGB", (16, 9)), "JPEG", quality=95, subsampling=0))
    )
    assert image.quantization == expected.quantization
    assert [layer[1:3] for layer in image.layer] == [(1, 1)] * 3


def test_a_moving_picture_gives_its_first_image(
    client: TestClient, settings: Settings
) -> None:
    first, second = (Image.new("RGB", (160, 90), one) for one in ("red", "blue"))
    content = as_file(first, "GIF", save_all=True, append_images=[second])
    image = crop_of(client, settings, content, **WHOLE)
    assert color_at(image, 0.5, 0.5) == pytest.approx((254, 0, 0), abs=4)


@pytest.mark.parametrize("name", ["Harbor.jpeg", "Harbor.JPG", "Harbor.png", "Harbor"])
def test_it_is_called_jpg(client: TestClient, name: str) -> None:
    id = sent(client, picture("JPEG", (320, 180)), name)["id"]
    assert name_for(client, id, cropped=True)["name"] == "Harbor.jpg"
    assert saved(client, id, crop=WHOLE)["artwork"]["filename"] == "Harbor.jpg"


def test_a_crop_is_a_work_of_its_own(client: TestClient, settings: Settings) -> None:
    content = picture("JPEG", (320, 180))
    whole = saved(client, sent(client, content)["id"])["artwork"]
    crop = saved(client, sent(client, content)["id"], crop=WHOLE)
    assert crop["already"] is False
    assert crop["artwork"]["id"] != whole["id"]
    assert crop["artwork"]["filename"] == "Harbor (2).jpg"
    # The same crop has the same bytes, so it hangs only once.
    again = saved(client, sent(client, content)["id"], crop=WHOLE)
    assert again["already"] is True
    assert again["artwork"]["id"] == crop["artwork"]["id"]


def test_a_crop_of_a_crop_never_is_that_same_file(client: TestClient) -> None:
    """Saved again with the same quality, a plain picture gives the same bytes."""
    plain = Image.new("RGB", (160, 90), (200, 30, 90))
    content = as_file(plain, "JPEG", quality=95, subsampling=0)
    whole = saved(client, sent(client, content)["id"])["artwork"]
    crop = saved(client, sent(client, content)["id"], crop=WHOLE)
    assert crop["already"] is False
    assert crop["artwork"]["id"] != whole["id"]


def test_a_crop_of_a_missing_work_hangs_beside_it(
    client: TestClient, settings: Settings
) -> None:
    content = picture("JPEG", (320, 180))
    whole = saved(client, sent(client, content)["id"])["artwork"]
    (settings.art_root / whole["relative_path"]).unlink()
    rescan(client)
    crop = saved(client, sent(client, content)["id"], crop=WHOLE)
    assert crop["already"] is False


def test_when_it_cannot_be_made_nothing_is_added(
    client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = file_snapshot(settings.art_root)
    id = sent(client, picture("JPEG", (320, 180)))["id"]
    waiting = waiting_files(settings)

    def full(*_: Any, **__: Any) -> None:
        raise OSError(errno.ENOSPC, "No space left on device")

    with monkeypatch.context() as patch:
        patch.setattr(Image.Image, "save", full)
        answer = save(client, id, crop=WHOLE)
    assert answer.status_code == 507
    assert answer.json()["detail"]["kind"] == "own-disk-full"
    with monkeypatch.context() as patch:
        patch.setattr("artwall.adding.waiting.free_bytes", lambda _: 1000)
        assert save(client, id, crop=WHOLE).status_code == 507
    assert file_snapshot(settings.art_root) == before
    assert waiting_files(settings) == waiting
    assert saved(client, id, crop=WHOLE)["already"] is False
    assert [path.name for path in waiting_files(settings)] == ["about.json"]
