"""Reading a picture to add: whether Artwall takes it, what it is, and its preview."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import BinaryIO

from PIL import ExifTags, Image, ImageOps

from artwall.adding.exceptions import damaged, too_many_pixels, unknown_format
from artwall.adding.limits import MAX_PIXELS
from artwall.art_root.metadata import READING_ERRORS
from artwall.art_root.unfinished import has_whole_picture
from artwall.sending.picture import in_common_colors, on_ground

PREVIEW_EDGE = 4096
_PREVIEW_QUALITY = 90
# The last two are for a moving picture or pages that end halfway.
_READING_ERRORS = (*READING_ERRORS, EOFError, TypeError)

# The formats that scans find, with what their files start with. Pillow reads more.
_STARTS = {
    "BMP": (b"BM",),
    "GIF": (b"GIF87a", b"GIF89a"),
    "JPEG": (b"\xff\xd8\xff",),
    "PNG": (b"\x89PNG\r\n\x1a\n",),
    "TIFF": (b"II*\0", b"MM\0*", b"II+\0", b"MM\0+"),
}
# All of what else is in them has to be there too. The second picture in some photos is
# only a copy, which nothing shows.
_WITH_MORE_IMAGES = frozenset({"GIF", "PNG", "TIFF", "WEBP"})
# Pages of a TIFF, and the second picture in some photos, are no movement.
_CAN_MOVE = frozenset({"GIF", "PNG", "WEBP"})
_DATES = (
    ExifTags.Base.DateTimeOriginal,
    ExifTags.Base.DateTimeDigitized,
)
# In the first part of a file with either format, after its length. The page looks for
# the same, in frontend/src/features/adding/fileFormat.ts.
_BOX = b"ftyp"
_AVIF_BRANDS = frozenset({b"avif", b"avis"})
_HEIC_BRANDS = frozenset(
    {b"heic", b"heix", b"heim", b"heis", b"hevc", b"hevx", b"mif1", b"msf1"}
)


@dataclass(frozen=True)
class PictureFacts:
    """What is known about a picture from its content alone."""

    format: str
    width: int
    height: int
    """As it is seen, upright."""
    moves: bool
    turned: bool
    """It is stored in another way than it is seen, and a mark says how. Browsers do
    not follow that mark in every format."""
    has_date: bool
    has_place: bool
    """Whether a photo tells when and where it was taken, which goes along when the
    file is saved as it is."""
    needs_preview: bool = False
    """It is turned, and not every browser shows it upright by itself."""


def read_picture(path: Path) -> PictureFacts:
    """Read all of a picture, however its file is called.

    Raises PictureRefusedError. It can take 500 MB of memory, so read one at a time.
    """
    format_ = _format_of(path)
    try:
        # Its size first, without Pillow's own limit, which would only tell an error.
        with path.open("rb") as file:
            pixels = _pixels(file, format_)
        if pixels > MAX_PIXELS:
            raise too_many_pixels(pixels)
        with Image.open(path, formats=[format_]) as image:
            facts = _facts(image, format_)
            if format_ in _WITH_MORE_IMAGES:
                _read_every_image(image)
    except _READING_ERRORS as error:
        raise damaged() from error
    if not has_whole_picture(path):
        raise damaged()
    return facts


def _pixels(file: BinaryIO, format_: str) -> int:
    Image.init()
    factory, _ = Image.OPEN[format_]
    with factory(file, "") as image:
        return image.width * image.height


def _read_every_image(image: Image.Image) -> None:
    """Read each image of a moving picture, or each page. Raises what Pillow raises for
    one that is not whole."""
    for at in range(getattr(image, "n_frames", 1)):
        image.seek(at)
        image.load()


def _format_of(path: Path) -> str:
    """Return the format that the content of a file has. Raises PictureRefusedError."""
    with path.open("rb") as file:
        start = file.read(64)
    if start[:4] == b"RIFF" and start[8:12] == b"WEBP":
        return "WEBP"
    for format_, starts in _STARTS.items():
        if start.startswith(starts):
            return format_
    raise unknown_format(_unread_format(start))


def _unread_format(start: bytes) -> str | None:
    """Return the name of a format that phones and browsers save, and Artwall does not
    read."""
    if start[4:8] != _BOX:
        return None
    length = min(int.from_bytes(start[:4]), len(start))
    # The main brand, its version, and then the others that it goes by.
    brands = {start[8:12], *(start[at : at + 4] for at in range(16, length, 4))}
    if brands & _AVIF_BRANDS:
        return "AVIF"
    return "HEIC" if brands & _HEIC_BRANDS else None


def _facts(image: Image.Image, format_: str) -> PictureFacts:
    exif = image.getexif()
    orientation = exif.get(ExifTags.Base.Orientation, 1)
    width, height = image.size
    # Pillow gives the size of a TIFF as it is seen already, when the mark is one of the
    # TIFF's own, and not only in its XMP.
    own_marks = getattr(image, "tag_v2", {}) if format_ == "TIFF" else {}
    turned_already = ExifTags.Base.Orientation in own_marks
    if orientation in (5, 6, 7, 8) and not turned_already:
        width, height = height, width
    turned = orientation in range(2, 9)
    details = exif.get_ifd(ExifTags.IFD.Exif)
    place = exif.get_ifd(ExifTags.IFD.GPSInfo)
    return PictureFacts(
        format=format_,
        width=width,
        height=height,
        moves=format_ in _CAN_MOVE and bool(getattr(image, "is_animated", False)),
        turned=turned,
        needs_preview=turned and not (format_ == "JPEG" and _is_marked_in_exif(image)),
        has_date=any(details.get(tag) for tag in _DATES)
        or bool(exif.get(ExifTags.Base.DateTime)),
        has_place=ExifTags.GPS.GPSLatitude in place,
    )


def _is_marked_in_exif(image: Image.Image) -> bool:
    """Tell whether the EXIF says how a picture stands upright, which every browser
    follows in a JPEG. Pillow also follows its XMP, and no browser does."""
    exif = Image.Exif()
    exif.load(image.info.get("exif", b""))
    return ExifTags.Base.Orientation in exif


def make_preview(path: Path) -> bytes:
    """Return a picture as a JPEG that every browser shows, upright and in sRGB."""
    with Image.open(path, formats=[*_STARTS, "WEBP"]) as opened:
        # Much less to read for a large JPEG.
        opened.draft("RGB", (PREVIEW_EDGE, PREVIEW_EDGE))
        image = ImageOps.exif_transpose(opened)
    image.thumbnail((PREVIEW_EDGE, PREVIEW_EDGE), Image.Resampling.LANCZOS)
    image = on_ground(in_common_colors(image), "#000000")
    written = BytesIO()
    image.save(written, "JPEG", quality=_PREVIEW_QUALITY)
    return written.getvalue()
