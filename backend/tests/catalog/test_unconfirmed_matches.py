"""The mark of a match that no picture confirmed, through all that happens to a work."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from artwall.artworks.origins import Origin, OriginField
from artwall.catalog.choices import EVERYTHING, Choices, chosen
from artwall.catalog.curation import Curation
from artwall.catalog.edit import ArtworkEdit
from artwall.catalog.store import Catalog
from artwall.core.codes import told
from support.queue_runs import art_catalog

MUSEUM = Origin("source", "Museum", "https://museum.example/works/1")
OTHER = Origin("source", "Other museum", "https://other.example/works/1")
CONFIRMED = Curation(
    "curated",
    "Found it.",
    fields={
        "title": ("La Rochelle", MUSEUM),
        "artist": ("Paul Signac", MUSEUM),
        "year": (1912, MUSEUM),
    },
)
NOT_CONFIRMED = replace(CONFIRMED, match_not_confirmed=True)
NO_MATCH = Curation("unable-to-match", "No match now.")
MISSING_ONLY = chosen(["details"], again=False)


@pytest.fixture
def catalog(tmp_path: Path) -> Catalog:
    return art_catalog(tmp_path, ["A/1.png"])


@pytest.fixture
def work(catalog: Catalog) -> str:
    [record] = catalog.snapshot_page(100, 0).records
    return record.id


def is_marked(catalog: Catalog, work: str) -> bool:
    record = catalog.get(work)
    assert record is not None
    return record.match_not_confirmed


def test_a_later_run_that_confirms_the_match_takes_the_mark_away(
    catalog: Catalog, work: str
) -> None:
    assert not is_marked(catalog, work)
    catalog.save_curation(work, NOT_CONFIRMED)
    assert is_marked(catalog, work)

    catalog.queue.add([work], "first")
    assert is_marked(catalog, work)
    catalog.save_curation(work, CONFIRMED)

    assert not is_marked(catalog, work)


def test_checking_the_work_takes_the_mark_away(catalog: Catalog, work: str) -> None:
    """Whatever the user saves: that is how Artwall knows that they looked at it."""
    catalog.save_curation(work, NOT_CONFIRMED)

    catalog.save_edit(work, ArtworkEdit({"year": 1913}))

    record = catalog.get(work)
    assert record is not None
    assert record.curation_status == "checked-by-you"
    assert not record.match_not_confirmed
    # Nor does it return when a new run finds nothing.
    catalog.save_curation(work, NO_MATCH)
    assert not is_marked(catalog, work)


@pytest.mark.parametrize(
    ("curation", "choices"),
    [
        (NO_MATCH, EVERYTHING),
        (NO_MATCH, Choices(frozenset({"style", "tags"}))),
        (CONFIRMED, Choices(frozenset({"tags"}))),
    ],
    ids=["no match", "style and tags", "a match that is not looked at"],
)
def test_a_run_that_keeps_the_match_keeps_the_mark(
    catalog: Catalog, work: str, curation: Curation, choices: Choices
) -> None:
    catalog.save_curation(work, NOT_CONFIRMED)
    catalog.queue.add([work], "chosen", choices)

    catalog.save_curation(work, curation, choices=choices)

    record = catalog.get(work)
    assert record is not None
    assert (record.curation_status, record.title) == ("curated", "La Rochelle")
    assert record.match_not_confirmed


def test_a_run_that_keeps_a_confirmed_match_adds_no_mark(
    catalog: Catalog, work: str
) -> None:
    catalog.save_curation(work, CONFIRMED)

    catalog.save_curation(work, NO_MATCH)
    # It has every detail already, so nothing of this match is saved.
    catalog.save_curation(work, NOT_CONFIRMED, choices=MISSING_ONLY)

    assert not is_marked(catalog, work)


def test_a_detail_that_an_unconfirmed_match_fills_in_brings_the_mark(
    catalog: Catalog, work: str
) -> None:
    without_year = {
        name: value for name, value in CONFIRMED.fields.items() if name != "year"
    }
    catalog.save_curation(work, replace(CONFIRMED, fields=without_year))

    catalog.save_curation(work, NOT_CONFIRMED, choices=MISSING_ONLY)

    assert is_marked(catalog, work)


@pytest.mark.parametrize(
    ("title", "marked"), [("la  rochelle", False), ("Another harbour", True)]
)
def test_filling_in_only_what_is_missing_confirms_only_the_match_that_it_has(
    catalog: Catalog, work: str, title: str, marked: bool
) -> None:
    """Its title stays, so a match with another one says nothing about it."""
    catalog.save_curation(work, NOT_CONFIRMED)
    other = {**CONFIRMED.fields, "title": (title, OTHER)}
    other |= {"artist": ("Paul Signac", OTHER), "year": (1912, OTHER)}

    catalog.save_curation(work, replace(CONFIRMED, fields=other), choices=MISSING_ONLY)

    assert is_marked(catalog, work) is marked


def test_a_match_that_changes_nothing_of_the_user_is_marked_as_well(
    catalog: Catalog, work: str
) -> None:
    mine = ArtworkEdit({"title": "Mine", "artist": "Me", "year": 1900})
    catalog.save_edit(work, mine)

    catalog.save_curation(work, NOT_CONFIRMED)

    record = catalog.get(work)
    assert record is not None
    assert (record.title, record.curation_status) == ("Mine", "curated")
    assert record.match_not_confirmed


def test_giving_up_on_a_work_keeps_the_mark_of_its_match(
    catalog: Catalog, work: str
) -> None:
    catalog.save_curation(work, NOT_CONFIRMED)
    catalog.queue.add([work], "first")

    for _ in range(3):
        [taken] = catalog.queue.take(1)
        catalog.queue.failed(taken.artwork_id, told("gave-up-after-time"))

    assert is_marked(catalog, work)


def test_a_waiting_work_that_is_no_art_any_more_has_no_match_and_no_mark(
    catalog: Catalog, work: str
) -> None:
    catalog.save_curation(work, NOT_CONFIRMED)
    catalog.queue.add([work], "first")

    catalog.folder_marks.mark("", "other")

    record = catalog.get(work)
    assert record is not None
    assert record.curation_status == "not-curated"
    assert not record.match_not_confirmed


OIL = Origin("source", "The Met", "https://met.example/oil")
WATERCOLOUR = Origin("source", "Wikidata", "https://wikidata.example/watercolour")
TITLE, ARTIST = "Light at Two Lights", "Edward Hopper"
TOLD = "The light in Maine. Hopper painted it in oil."


def hopper(origin: Origin, year: int | None, description: str | None) -> Curation:
    """A match with what the source of this origin tells."""
    fields: dict[OriginField, tuple[str | int, Origin]] = {
        "title": (TITLE, origin),
        "artist": (ARTIST, origin),
    }
    if year:
        fields["year"] = (year, origin)
    if description:
        rewritten = Origin("curator", origin.name, origin.link)
        fields["description"] = (description, rewritten)
    return Curation("curated", "Found it.", fields=fields)


@pytest.mark.parametrize(
    ("oil", "confirmed", "choices", "marked"),
    [
        ((1929, None), (1927, None), MISSING_ONLY, True),
        ((None, TOLD), (1927, None), MISSING_ONLY, True),
        ((1929, None), (1929, None), MISSING_ONLY, False),
        ((None, None), (1927, None), MISSING_ONLY, False),
        ((1929, None), (None, None), EVERYTHING, True),
        ((1929, TOLD), (1927, None), EVERYTHING, True),
        ((1929, TOLD), (1927, "Watercolour on paper."), EVERYTHING, False),
    ],
    ids=[
        "another year stays",
        "a description stays",
        "the same year",
        "nothing else stays",
        "a year that the match lacks stays",
        "a description that the match lacks stays",
        "all is replaced",
    ],
)
def test_the_mark_stays_with_a_detail_that_the_confirmed_match_does_not_confirm(
    catalog: Catalog,
    work: str,
    oil: tuple[int | None, str | None],
    confirmed: tuple[int | None, str | None],
    choices: Choices,
    marked: bool,
) -> None:
    """The oil painting has the title and the artist of the user's watercolour."""
    wrong = replace(hopper(OIL, *oil), match_not_confirmed=True)
    catalog.save_curation(work, wrong)

    catalog.save_curation(work, hopper(WATERCOLOUR, *confirmed), choices=choices)

    assert is_marked(catalog, work) is marked


def test_a_run_that_confirms_the_same_result_confirms_all_that_came_from_it(
    catalog: Catalog, work: str
) -> None:
    """Also a description that it does not give again."""
    first = replace(hopper(OIL, 1929, TOLD), match_not_confirmed=True)
    catalog.save_curation(work, first)

    catalog.save_curation(work, hopper(OIL, None, None), choices=MISSING_ONLY)

    assert not is_marked(catalog, work)


def test_what_the_user_filled_in_never_keeps_the_mark(
    catalog: Catalog, work: str
) -> None:
    mine = ArtworkEdit({"title": "Mine", "year": 1900, "description": "My own."})
    catalog.save_edit(work, mine)
    wrong = replace(hopper(OIL, 1929, TOLD), match_not_confirmed=True)
    catalog.save_curation(work, wrong)
    assert is_marked(catalog, work)

    catalog.save_curation(work, hopper(WATERCOLOUR, 1927, None))

    assert not is_marked(catalog, work)
