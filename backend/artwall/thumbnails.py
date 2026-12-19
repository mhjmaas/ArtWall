from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path

from PIL import Image, ImageOps

from artwall.scanner import ArtworkRecord

CACHE_VERSION = "artwall-thumbnail-v1"
MAX_EDGE = 768
WEBP_QUALITY = 85


class ThumbnailStore:
    """Generate content-keyed WebP thumbnails in the private data directory."""

    def __init__(self, art_root: Path, data_dir: Path) -> None:
        self.art_root = art_root.resolve()
        self.cache_dir = data_dir / "thumbnails"

    def source_path(self, record: ArtworkRecord) -> Path:
        relative = Path(record.relative_path)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Artwork path escapes the art root")
        source = (self.art_root / relative).resolve()
        try:
            source.relative_to(self.art_root)
        except ValueError as error:
            raise ValueError("Artwork path escapes the art root") from error
        if not source.is_file():
            raise FileNotFoundError(f"Artwork source is missing: {record.relative_path}")
        return source

    def destination(self, record: ArtworkRecord) -> Path:
        key_material = f"{CACHE_VERSION}:{MAX_EDGE}:{WEBP_QUALITY}:{record.sha256}"
        key = hashlib.sha256(key_material.encode("ascii")).hexdigest()
        return self.cache_dir / f"{key}.webp"

    @staticmethod
    def _valid_cache_file(path: Path) -> bool:
        if not path.is_file() or path.stat().st_size == 0:
            return False
        try:
            with Image.open(path) as image:
                image.verify()
        except (OSError, ValueError, SyntaxError):
            return False
        return True

    def get(self, record: ArtworkRecord) -> Path:
        destination = self.destination(record)
        if self._valid_cache_file(destination):
            return destination

        source = self.source_path(record)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=".thumbnail-", suffix=".webp", dir=self.cache_dir
        )
        os.close(descriptor)
        temporary = Path(temporary_name)
        try:
            with Image.open(source) as opened:
                image = ImageOps.exif_transpose(opened)
                image.thumbnail((MAX_EDGE, MAX_EDGE), Image.Resampling.LANCZOS)
                if image.mode not in {"RGB", "RGBA"}:
                    image = image.convert(
                        "RGBA" if "A" in image.getbands() else "RGB"
                    )
                image.save(
                    temporary,
                    format="WEBP",
                    quality=WEBP_QUALITY,
                    method=6,
                )
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return destination
