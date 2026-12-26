"""How large a picture to add may be, wherever Artwall runs, and how a system tells that a
disk does not take it."""

from __future__ import annotations

import errno

MAX_BYTES = 200_000_000
"""The page checks it too, in frontend/src/features/adding/problems.ts."""
MAX_PIXELS = 170_000_000
"""Pillow refuses to open more than about 179 million."""
MIN_FREE_BYTES = 500_000_000
"""What always stays free for the catalog, which is on the same disk."""
DISK_FULL = (errno.ENOSPC, errno.EDQUOT)
"""How a system tells that a disk, or the part of it that a user may fill, is full."""
NOT_ALLOWED = (errno.EACCES, errno.EPERM, errno.EROFS)
"""How it tells that Artwall may only read there."""
