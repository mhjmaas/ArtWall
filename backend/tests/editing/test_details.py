"""Checking details that belong to no artwork yet."""

from __future__ import annotations

from functools import partial
from pathlib import Path
from typing import Any, Protocol

import pytest
from fastapi import HTTPException

from artwall.artworks.origins import Origin
from artwall.catalog.saving.edit import ArtworkEdit
from artwall.catalog.store import Catalog
from artwall.core.codes import ToldCode, told
from artwall.editing.details import checked_details
from artwall.lookup.results.recent import RecentResults
from artwall.lookup.results.result import SourceResult
from artwall.lookup.sources.source import FieldMapping, Source
from support.told_codes import told_of_fields

LINK = "https://museum.example/harbor"
FOUND = SourceResult(
    title="Harbor",
    artist="Ada Painter",
    year=1888,
    style="Harborism",
    description="A quiet harbor.",
    tags=("sea",),
    picture=None,
    link=LINK,
)
MUSEUM = Source(
    id="museum",
    name="Museum",
    enabled=True,
    search_address="https://museum.example/search?q={query}",
    results_path="data",
    details_address="",
    fields=FieldMapping(title="title"),
)
FROM_MUSEUM = Origin("source", "Museum", LINK)


class DetailsCheck(Protocol):
    """Checks details that belong to no artwork."""

    def __call__(
        self, payload: dict[str, Any], *, title_may_be_empty: bool = False
    ) -> ArtworkEdit: ...


@pytest.fixture
def recent() -> RecentResults:
    """Remember the results of a lookup, of which there are none yet."""
    return RecentResults()


@pytest.fixture
def check(tmp_path: Path, recent: RecentResults) -> DetailsCheck:
    """Check details with the lists of an empty catalog."""
    catalog = Catalog(tmp_path)
    catalog.initialize()
    return partial(checked_details, catalog, recent)


def problems(error: HTTPException) -> dict[str, ToldCode]:
    """Return what was wrong with each field."""
    assert error.status_code == 422
    detail: Any = error.detail
    return told_of_fields(detail)


def test_details_are_tidied_without_an_artwork(check: DetailsCheck) -> None:
    """Names, styles, and lengths go by the rules of the edit form."""
    edit = check(
        {
            "title": "  Boats  at\trest ",
            "artist": " ",
            "style": "ukiyo-E",
            "tags": [" two  spaces ", ""],
        }
    )
    assert edit.changes == {
        "title": "Boats at rest",
        "artist": None,
        "style": "Ukiyo-e",
        "tags": ("two spaces",),
    }


@pytest.mark.parametrize(
    ("details", "expected"),
    [
        ({"title": "x" * 501}, {"title": told("text-too-long", most=500)}),
        ({"year": 3000}, {"year": told("year-not-accepted", first=1, last=2100)}),
        ({"style": "Doodles"}, {"style": told("style-not-in-list")}),
        ({"tags": ["x" * 101]}, {"tags": told("name-too-long", most=100)}),
        (
            {"collections": ["bell\u0007"]},
            {"collections": told("characters-not-shown")},
        ),
        (
            {"collections": [str(n) for n in range(101)]},
            {"collections": told("too-many-names", most=100)},
        ),
    ],
)
@pytest.mark.parametrize("title_may_be_empty", [True, False])
def test_problems_are_the_same_without_an_artwork(
    check: DetailsCheck,
    details: dict[str, Any],
    expected: dict[str, ToldCode],
    title_may_be_empty: bool,
) -> None:
    """No name is there already, so none may be anything."""
    with pytest.raises(HTTPException) as refused:
        check(details, title_may_be_empty=title_may_be_empty)
    assert problems(refused.value) == expected


@pytest.mark.parametrize("title", ["", " ", None])
def test_only_who_allows_it_gets_an_empty_title(
    check: DetailsCheck, title: str | None
) -> None:
    """An artwork needs one, and a picture to add does not."""
    assert check({"title": title}, title_may_be_empty=True).changes == {"title": ""}
    with pytest.raises(HTTPException) as refused:
        check({"title": title})
    assert problems(refused.value) == {"title": told("title-missing")}


def test_found_values_have_their_source_without_an_artwork(
    check: DetailsCheck, recent: RecentResults
) -> None:
    """Also a style that the list does not have, and not what was typed since."""
    [reference] = recent.remember(MUSEUM, [FOUND])
    edit = check(
        {
            "artist": "Ada Painter",
            "year": 1889,
            "style": "Harborism",
            "tags": ["sea", "dusk"],
            "found": {
                "artist": reference,
                "year": reference,
                "style": reference,
                "tags": {"sea": reference},
            },
        }
    )
    assert edit.changes["style"] == "Harborism"
    assert edit.origins.fields == {"artist": FROM_MUSEUM, "style": FROM_MUSEUM}
    assert edit.origins.tags == {"sea": FROM_MUSEUM}


def test_nothing_filled_in_is_fine_for_the_checks(check: DetailsCheck) -> None:
    """Whether there is something to save is up to who saves it."""
    assert check({}).changes == {}
