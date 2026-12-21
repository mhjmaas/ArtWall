"""Files that tests put in the art root and find in the data directory."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from PIL import Image

from artwall.core.config import Settings
from artwall.thumbnails.store import OWN_FOLDER


def make_image(path: Path, color: tuple[int, int, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (32, 24), color).save(path)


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
