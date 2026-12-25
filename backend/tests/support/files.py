"""Files that tests put in the art root and find in the data directory."""

from __future__ import annotations

import hashlib
import json
from io import BytesIO
from pathlib import Path

from PIL import Image

from artwall.core.config import Settings
from artwall.thumbnails.store import OWN_FOLDER


def make_image(path: Path, color: tuple[int, int, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (32, 24), color).save(path)


def make_huge_picture(path: Path) -> None:
    """Save a picture with more pixels than Pillow agrees to open, in a small file."""
    Image.new("1", (15000, 13000)).save(path)


def make_detailed_jpeg() -> bytes:
    """Return a JPEG that is long enough to be cut off in the middle."""
    content = BytesIO()
    Image.effect_noise((300, 200), 90).save(content, "JPEG", quality=90)
    return content.getvalue()


def with_another_density(jpeg: bytes) -> bytes:
    """Return a JPEG of the same size with other content, that shows the same."""
    at = 15  # In the header, the low byte of how many dots go into an inch.
    return jpeg[:at] + bytes([jpeg[at] ^ 0xFF]) + jpeg[at + 1 :]


def hang_pictures(art_root: Path, count: int) -> None:
    """Add pictures that all differ to the Many folder."""
    for index in range(count):
        color = (index % 250, index // 250, 90)
        make_image(art_root / "Many" / f"Work {index:03}.png", color)


def file_snapshot(root: Path) -> dict[str, tuple[str, int]]:
    return {
        path.relative_to(root).as_posix(): (
            hashlib.sha256(path.read_bytes()).hexdigest(),
            path.stat().st_mtime_ns,
        )
        for path in root.rglob("*")
        if path.is_file()
    }


def thumbnail_folder(settings: Settings) -> Path:
    """Return where Artwall keeps thumbnails."""
    return settings.art_root / OWN_FOLDER / "thumbnails"


def cache_files(settings: Settings) -> list[Path]:
    """Return generated and temporary WebP cache paths."""
    return sorted(thumbnail_folder(settings).glob("*.webp"))


def describe_sunset(art_root: Path, **fields: object) -> None:
    """Describe the Sunset One artwork."""
    (art_root / "Albums" / "Sunset_One.json").write_text(
        json.dumps(fields), encoding="utf-8"
    )


def put_in(picture: Path, *collections: str) -> None:
    """Put an artwork in collections through its sidecar."""
    picture.with_suffix(".json").write_text(
        json.dumps({"collections": collections}), encoding="utf-8"
    )
