"""Reading the addresses that carry an Artwork ID or a name."""

from __future__ import annotations

import re

from artwall.core.addresses import from_address


def plain(url: str) -> str:
    """Return an address with what it carries written out, to look for a file."""
    # A query quotes the mark, and a path does not.
    return re.sub(r"(?:~|%7E)([\w-]+)", lambda found: from_address(f"~{found[1]}"), url)
