"""The periods that years are filtered and grouped by, each a code with its years."""

from __future__ import annotations

from collections.abc import Iterable

NO_YEAR = "no-year"
PERIODS = (
    "before-1600",
    "1600-1699",
    "1700-1799",
    "1800-1849",
    *(f"{decade}-{decade + 9}" for decade in range(1850, 1950, 10)),
    "from-1950",
    NO_YEAR,
)
"""Every period in the order of time. The browser reads the years in the codes."""

OLD_PERIODS = {
    "Before 1600": "before-1600",
    "1600s": "1600-1699",
    "1700s": "1700-1799",
    "1800 to 1849": "1800-1849",
    **{f"{decade}s": f"{decade}-{decade + 9}" for decade in range(1850, 1950, 10)},
    "1950 and later": "from-1950",
    "Year unknown": NO_YEAR,
}
"""The periods by the words that addresses and catalogs had for them before structure
15. Old addresses work for good, so none of them ever goes."""


def period_of(year: int | None) -> str:
    """Return the period of a year. Files without a date can have the year 0."""
    if not year:
        return NO_YEAR
    if year < 1600:
        return "before-1600"
    if year < 1800:
        century = year // 100 * 100
        return f"{century}-{century + 99}"
    if year < 1850:
        return "1800-1849"
    decade = year // 10 * 10
    return f"{decade}-{decade + 9}" if year < 1950 else "from-1950"


def present_periods(values: Iterable[str]) -> list[str]:
    """Return periods by their codes, also those that a request names the old way."""
    return list(dict.fromkeys(OLD_PERIODS.get(value, value) for value in values))
