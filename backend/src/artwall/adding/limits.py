"""How large a picture to add may be, wherever Artwall runs."""

from __future__ import annotations

MAX_BYTES = 200_000_000
"""The page checks it too, in frontend/src/features/adding/problems.ts."""
MAX_PIXELS = 170_000_000
"""Pillow refuses to open more than about 179 million."""
MIN_FREE_BYTES = 500_000_000
"""What always stays free for the catalog, which is on the same disk."""
