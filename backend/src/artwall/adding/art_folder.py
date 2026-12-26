"""Whether the art root still has the art that the catalog knows."""

from __future__ import annotations

from pathlib import Path

from artwall.art_root.scanner import find_images
from artwall.catalog.files.adding import ArtAdder


def is_art_away(art_root: Path, adder: ArtAdder) -> bool:
    """Tell whether all art is gone: its drive is probably away. The next scan would
    find a new picture alone, and make every other work missing."""
    if not adder.has_art():
        return False
    try:
        return next(find_images(art_root, art_root), None) is None
    except OSError:
        return True
