"""Read embedded image metadata and validated JSON sidecars."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, IptcImagePlugin

from artwall.artworks.sidecar import Sidecar
from artwall.languages.codes import language_from
from artwall.languages.offered import NOT_KNOWN

logger = logging.getLogger(__name__)

EXIF_ORIENTATION = 274
EXIF_IMAGE_DESCRIPTION = 270
EXIF_XP_TITLE = 40091
EXIF_ARTIST = 315
EXIF_DATE_TIME_ORIGINAL = 36867
EXIF_DATE_TIME_DIGITIZED = 36868
EXIF_DATE_TIME = 306
EXIF_XP_KEYWORDS = 40094
IPTC_OBJECT_NAME = (2, 5)
IPTC_BY_LINE = (2, 80)
IPTC_DATE_CREATED = (2, 55)
IPTC_KEYWORDS = (2, 25)
# What Pillow and the file system raise for a picture that cannot be read. The last is
# for one of so many pixels that Pillow refuses it, and is no kind of the others.
READING_ERRORS = (
    OSError,
    ValueError,
    SyntaxError,
    IndexError,
    KeyError,
    Image.DecompressionBombError,
)


@dataclass(frozen=True)
class ImageMetadata:
    """Embedded image properties and metadata merged from IPTC and EXIF."""

    width: int | None = None
    height: int | None = None
    orientation: int | None = None
    format: str | None = None
    title: str | None = None
    artist: str | None = None
    year: int | None = None
    tags: tuple[str, ...] = ()


def _decode_bytes(value: bytes) -> str:
    if value.startswith((b"\xff\xfe", b"\xfe\xff")):
        encoding = "utf-16"
    elif len(value) >= 2 and len(value) % 2 == 0:
        even_nulls = value[0::2].count(0)
        odd_nulls = value[1::2].count(0)
        if max(even_nulls, odd_nulls) > len(value) // 4:
            encoding = "utf-16-le" if odd_nulls > even_nulls else "utf-16-be"
        else:
            return value.decode("utf-8", errors="replace")
    else:
        return value.decode("utf-8", errors="replace")
    try:
        return value.decode(encoding).replace("\x00", "")
    except UnicodeError:
        return value.decode("utf-8", errors="replace")


def _text(value: object) -> str | None:
    if isinstance(value, bytes):
        value = _decode_bytes(value)
    if not isinstance(value, str):
        return None
    return value.strip() or None


def _year(value: object) -> int | None:
    text = _text(value)
    if text is None:
        return None
    match = re.match(r"\s*(\d{4})", text)
    if match is None:
        return None
    try:
        return int(match.group(1))
    except ValueError:
        return None


def _keywords(value: object) -> tuple[str, ...]:
    values = value if isinstance(value, (list, tuple)) else [value]
    keywords: list[str] = []
    for item in values:
        text = _text(item)
        if text is None:
            continue
        for keyword in re.split(r"[;\n\x00]+", text):
            keyword = keyword.strip()
            if keyword and keyword not in keywords:
                keywords.append(keyword)
    return tuple(keywords)


def read_image_metadata(path: Path) -> ImageMetadata:
    """Read embedded metadata, reporting failures without dropping the image."""
    try:
        with Image.open(path) as image:
            exif = image.getexif()
            orientation = exif.get(EXIF_ORIENTATION)
            exif_title = _text(exif.get(EXIF_IMAGE_DESCRIPTION)) or _text(
                exif.get(EXIF_XP_TITLE)
            )
            exif_artist = _text(exif.get(EXIF_ARTIST))
            exif_year = (
                _year(exif.get(EXIF_DATE_TIME_ORIGINAL))
                or _year(exif.get(EXIF_DATE_TIME_DIGITIZED))
                or _year(exif.get(EXIF_DATE_TIME))
            )
            try:
                iptc = IptcImagePlugin.getiptcinfo(image) or {}
            except (OSError, ValueError, SyntaxError, IndexError, KeyError) as error:
                logger.warning("Could not read IPTC metadata from %s: %s", path, error)
                iptc = {}
            title = _text(iptc.get(IPTC_OBJECT_NAME)) or exif_title
            artist = _text(iptc.get(IPTC_BY_LINE)) or exif_artist
            year = _year(iptc.get(IPTC_DATE_CREATED)) or exif_year
            tags = tuple(
                dict.fromkeys(
                    (
                        *_keywords(iptc.get(IPTC_KEYWORDS)),
                        *_keywords(exif.get(EXIF_XP_KEYWORDS)),
                    )
                )
            )
            return ImageMetadata(
                width=image.width,
                height=image.height,
                orientation=orientation if isinstance(orientation, int) else None,
                format=image.format,
                title=title,
                artist=artist,
                year=year,
                tags=tags,
            )
    except READING_ERRORS as error:
        logger.warning("Could not read image metadata from %s: %s", path, error)
        return ImageMetadata()


def _sidecar_text(value: object, field: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string")
    # JSON can hold lone surrogates, which the catalog cannot store.
    value.encode("utf-8")
    return _text(value)


def _sidecar_year(value: object) -> int | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("year must be an integer")
    return value


def _sidecar_list(value: object, field: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"{field} must be an array of strings")
    return tuple(item.strip() for item in value if item.strip())


def read_sidecar(path: Path, log_level: int) -> Sidecar | None:
    """Read one sidecar, reporting and ignoring invalid JSON or field types. A language
    that is none is ignored by itself. Return None when the file cannot be read, which
    may pass without a change of the file."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except OSError as error:
        logger.log(log_level, "Ignoring sidecar %s: %s", path, error)
        return None
    except ValueError as error:
        logger.log(log_level, "Ignoring sidecar %s: %s", path, error)
        return Sidecar()
    try:
        value = json.loads(text)
        if not isinstance(value, dict):
            raise ValueError("expected one JSON object")
        language = language_from(value.get("language"))
        if language == NOT_KNOWN and value.get("language") is not None:
            logger.log(log_level, "Ignoring the language of %s, which is none", path)
        return Sidecar(
            title=_sidecar_text(value.get("title"), "title"),
            artist=_sidecar_text(value.get("artist"), "artist"),
            year=_sidecar_year(value.get("year")),
            tags=_sidecar_list(value.get("tags"), "tags"),
            collections=_sidecar_list(value.get("collections"), "collections"),
            description=_sidecar_text(value.get("description"), "description"),
            language=language,
        )
    # Nested too deeply for the reader of JSON is the last one.
    except (ValueError, RecursionError) as error:
        logger.log(log_level, "Ignoring sidecar %s: %s", path, error)
        return Sidecar()
