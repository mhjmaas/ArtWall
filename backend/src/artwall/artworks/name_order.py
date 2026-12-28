"""The one order of names: of the groups on the wall, the filters, and the lists.

The browser shows names in the order in which it gets them. English and Dutch have the
same order. A language with one of its own, such as Swedish, where Åkerman comes after
Zorn, has to change what comes out of name_order.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from functools import lru_cache
from typing import TypeVar

from artwall.artworks.search_text import searchable

_NUMBER = re.compile(r"[0-9]+")
_Key = TypeVar("_Key")


# Names are ordered again for every snapshot, and they are nearly always the same.
@lru_cache(maxsize=20_000)
def name_order(name: str) -> tuple[str, str]:
    """Return what to order a name by, as it is written: without regard to capitals and
    accents, with signs first, then numbers by their size, and then letters."""
    letters = searchable(name)
    if not letters.replace(" ", "").isalpha():
        letters = "".join(map(_with_signs_first, letters))
        letters = _NUMBER.sub(_by_size, letters)
    # Names that are equal but for that keep one order too.
    return letters, name


def _with_signs_first(letter: str) -> str:
    """Put a sign, such as a quotation mark, between the space and the digits."""
    return f"!{letter}" if unicodedata.category(letter)[0] in "PS" else letter


def _by_size(number: re.Match[str]) -> str:
    """Write a number so that a longer one comes after a shorter one."""
    digits = number[0].lstrip("0")
    return f"0{chr(len(digits))}{digits}"


def in_name_order(names: Mapping[_Key, str]) -> dict[_Key, str]:
    """Return things with their names in the order of those. Of two with the same name,
    the one that came first stays first."""
    return dict(sorted(names.items(), key=lambda one: name_order(one[1])))
