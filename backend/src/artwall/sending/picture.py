"""Making the picture that a Frame gets, so that it shows the whole artwork as the send
panel does. The original is only read."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO

from PIL import Image, ImageChops, ImageCms, ImageOps

MAX_BYTES = 10_000_000
"""What FrameDeck found that every Frame takes."""
_QUALITIES = (95, 90, 85, 75, 60, 40)
_BLACK = "#000000"


@dataclass(frozen=True)
class ReadyPicture:
    """A JPEG for the TV."""

    data: bytes
    width: int
    height: int


def ready_picture(
    original: bytes, screen: tuple[int, int], mat_color: str | None
) -> ReadyPicture:
    """Return the artwork upright and no larger than the screen.

    Without a mat it is in the middle of a black picture with the shape of the screen,
    because the TV would crop another shape to fill its screen. With a mat it keeps its
    own shape, which the TV puts the mat around.
    """
    with Image.open(BytesIO(original)) as opened:
        # Much faster for large JPEGs. The TV never needs more than its screen has,
        # and a picture on its side has to be as large both ways.
        opened.draft("RGB", (max(screen), max(screen)))
        image = in_common_colors(ImageOps.exif_transpose(opened))
    image = on_ground(image, mat_color or _BLACK)
    if mat_color is None:
        image = ImageOps.pad(image, screen, Image.Resampling.LANCZOS, color=_BLACK)
    else:
        image.thumbnail(screen, Image.Resampling.LANCZOS)
    return ReadyPicture(_as_jpeg(image), image.width, image.height)


def in_common_colors(image: Image.Image) -> Image.Image:
    """Return the picture in sRGB, because a TV does not read color profiles."""
    profile = image.info.get("icc_profile")
    if not profile or image.mode not in ("RGB", "RGBA", "CMYK", "L"):
        return image
    has_alpha = image.mode == "RGBA"
    try:
        converted = ImageCms.profileToProfile(
            image,
            ImageCms.ImageCmsProfile(BytesIO(profile)),
            ImageCms.createProfile("sRGB"),
            outputMode="RGBA" if has_alpha else "RGB",
        )
    except (ImageCms.PyCMSError, OSError, ValueError):
        # A broken profile, or one for other colors than the picture has.
        return image
    return converted or image


def on_ground(image: Image.Image, color: str) -> Image.Image:
    """Return the picture without transparency, on what would show through it."""
    if image.mode.startswith("I;16"):
        # Converting it would cut off all but the darkest grays.
        clear = image.info.get("transparency")
        seen = image.convert("I").point(lambda gray: gray / 256).convert("RGB")
        if clear is not None:
            seen.paste(color, mask=_with_gray(image, clear))
        return seen
    clear = image.info.get("transparency")
    if isinstance(clear, tuple) and max(clear) > 255:
        # Pillow makes 8 bits of the 16 of each color, but not of the one that is clear.
        image = image.copy()
        image.info["transparency"] = tuple(one >> 8 for one in clear)
    if "A" not in image.getbands() and "transparency" not in image.info:
        return image.convert("RGB")
    image = image.convert("RGBA")
    ground = Image.new("RGBA", image.size, color)
    return Image.alpha_composite(ground, image).convert("RGB")


def _with_gray(image: Image.Image, gray: int) -> Image.Image:
    """Return a mask of the pixels with one gray of 16 bits. Pillow only compares 8, so
    each half of them is compared by itself."""
    halves = Image.frombytes("LA", image.size, image.tobytes("raw", "I;16")).split()
    low, high = (
        half.point([255 if one == wanted else 0 for one in range(256)])
        for half, wanted in zip(halves, (gray & 255, gray >> 8), strict=True)
    )
    return ImageChops.darker(low, high)


def _as_jpeg(image: Image.Image) -> bytes:
    """Return the best JPEG that the TV takes."""
    data = b""
    for quality in _QUALITIES:
        written = BytesIO()
        image.save(written, "JPEG", quality=quality, subsampling=0, optimize=True)
        data = written.getvalue()
        if len(data) <= MAX_BYTES:
            break
    return data
