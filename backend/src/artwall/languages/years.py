"""Which years of a text a translation lacks.

Only a single year has to stay as it is. A decade, a century, and a range can be written
in several ways that are all right: "the 1880s" as "de jaren tachtig", "the 1600s" as "de
zeventiende eeuw", and "1665–67" as "1665–1667"."""

from __future__ import annotations

import re

_JOINS = r"[-‐‑–—/.,]"
# Not the start of "1880s" and "1880’s", nor a part of a range or a longer number.
_SINGLE_YEAR = re.compile(
    rf"(?<!\w)(?<!\d{_JOINS})(1\d{{3}}|20\d{{2}})(?!\w|['’]s|{_JOINS}\d)"
)
_NUMBER = re.compile(r"\d+")
# The end of a range, as in "1874–79", and a year without its century, as in "in ’79".
_CUT_SHORT = re.compile(rf"(?<!\d)(\d\d)\d\d{_JOINS}(\d\d)(?!\d)|['’‘](\d\d)(?!\d)")


def missing_years(original: str, translation: str) -> list[int]:
    """Return the single years of a text that its translation does not have, each once.
    Of decades it knows how English writes them."""
    there = set(_NUMBER.findall(translation))
    endings = set()
    for century, last, ending in _CUT_SHORT.findall(translation):
        there.add(century + last)
        endings.add(ending)
    years = dict.fromkeys(_SINGLE_YEAR.findall(original))
    return [
        int(year) for year in years if year not in there and year[2:] not in endings
    ]
