"""The small copies of pictures that go to the model."""

from __future__ import annotations

from io import BytesIO

from PIL import Image, ImageOps

# Enough to tell a style and similar works apart, and quick to send.
MAX_EDGE = 512
_QUALITY = 85
# Pillow's errors for what is no picture, besides a file that is gone.
UNREADABLE_ERRORS = (OSError, ValueError, SyntaxError, Image.DecompressionBombError)


def small_copy(picture: bytes) -> bytes:
    """Return a picture as a small JPEG, which every model that sees reads."""
    with Image.open(BytesIO(picture)) as opened:
        image = ImageOps.exif_transpose(opened)
        image.thumbnail((MAX_EDGE, MAX_EDGE), Image.Resampling.LANCZOS)
        copy = BytesIO()
        image.convert("RGB").save(copy, format="JPEG", quality=_QUALITY)
    return copy.getvalue()
