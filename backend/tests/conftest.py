from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from artwall.config import Settings
from artwall.main import create_app


def make_image(path: Path, color: tuple[int, int, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (32, 24), color).save(path)


def file_snapshot(root: Path) -> dict[str, tuple[str, int]]:
    return {
        path.relative_to(root).as_posix(): (
            hashlib.sha256(path.read_bytes()).hexdigest(),
            path.stat().st_mtime_ns,
        )
        for path in root.rglob("*")
        if path.is_file()
    }


def cache_files(settings: Settings) -> list[Path]:
    """Return generated and temporary WebP cache paths."""
    return sorted((settings.data_dir / "thumbnails").glob("*.webp"))


@pytest.fixture
def art_root(tmp_path: Path) -> Path:
    root = tmp_path / "art"
    make_image(root / "Albums" / "Sunset_One.jpg", (190, 80, 45))
    make_image(root / "Albums" / "Nested" / "Blue-Ray.png", (35, 80, 160))
    (root / "Albums" / "Copy.jpg").write_bytes(
        (root / "Albums" / "Sunset_One.jpg").read_bytes()
    )

    make_image(root / ".hidden.jpg", (1, 1, 1))
    make_image(root / ".private" / "secret.png", (2, 2, 2))
    make_image(root / "thumbnails" / "cached.jpg", (3, 3, 3))
    make_image(root / ".thumbnails" / "cached.png", (4, 4, 4))
    make_image(root / "Thumbs" / "cached.webp", (5, 5, 5))
    (root / "notes.txt").write_text("not an artwork", encoding="utf-8")
    return root


@pytest.fixture
def settings(art_root: Path, tmp_path: Path) -> Settings:
    return Settings(art_root=art_root, data_dir=tmp_path / "private-data")


@pytest.fixture
def client(settings: Settings):
    with TestClient(create_app(settings)) as test_client:
        yield test_client
