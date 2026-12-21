"""How an ID or a name travels in the address of a request.

An Artwork ID holds the file's path, and what is in front of Artwall may read its
letters as something else. Home Assistant decodes the path of an address once more on
the way, which cuts it at a "#" or "?", and refuses what looks like an attack to it,
such as "concat" with a "(" somewhere after it. So addresses carry such texts in
letters that mean nothing to anyone. The ID itself stays as it is.

The frontend does the same in frontend/src/lib/navigation/addressText.ts.
"""

from __future__ import annotations

import base64
import re
from typing import Annotated

from pydantic import AfterValidator

# No Artwork ID starts with it, and no proxy or browser encodes it.
_MARK = "~"
_ADDRESS = re.compile(r"~[A-Za-z0-9_-]+")


def to_address(text: str) -> str:
    """Write a text so that every proxy leaves it alone."""
    encoded = base64.urlsafe_b64encode(text.encode()).decode("ascii")
    return _MARK + encoded.rstrip("=")


def from_address(text: str) -> str:
    """Read what to_address wrote. Any other text is taken as it is."""
    if not _ADDRESS.fullmatch(text):
        return text
    encoded = text.removeprefix(_MARK)
    try:
        return base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)).decode()
    except ValueError:  # Letters that happen to look like an address.
        return text


# For a parameter of a route, in the path or after it.
Addressed = Annotated[str, AfterValidator(from_address)]
