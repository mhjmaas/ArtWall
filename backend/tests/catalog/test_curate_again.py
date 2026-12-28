"""Curating works again: what the user chose to look at, how a new run changes what
was found before, and choosing the works on the wall."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from artwall.artworks.origins import Origin
from artwall.catalog.active_filters import NO_FILTERS, ActiveFilters
from artwall.catalog.choices import EVERYTHING, Choices, chosen
from artwall.catalog.curation import CURATOR, Curation
from artwall.catalog.edit import ArtworkEdit
from artwall.catalog.queue.selection import Selection
from artwall.catalog.store import Catalog
from artwall.core.codes import ToldCode, told
from support.queue_runs import art_catalog

DETAILS_AGAIN = Choices(frozenset({"details"}), again=frozenset({"details"}))
ONLY_STYLE = Choices(frozenset({"style"}))


MUSEUM = Origin("source", "Museum", "https://museum.example/works/1")
MATCH = Curation(
    "curated",
    "Found it at the museum.",
    fields={
        "title": ("La Rochelle", MUSEUM),
        "artist": ("Paul Signac", MUSEUM),
        "style": ("Pointillism", CURATOR),
    },
)


def _id(catalog: Catalog, path: str) -> str:
    [found] = [
        record.id
        for record in catalog.snapshot_page(100, 0).records
        if record.relative_path == path
    ]
    return str(found)


def test_choices_of_a_work_that_waits_already_are_combined(tmp_path: Path) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png", "A/2.png"])
    one, two = _id(catalog, "A/1.png"), _id(catalog, "A/2.png")

    catalog.queue.add([one, two], "chosen", ONLY_STYLE)
    catalog.queue.add([one], "chosen", DETAILS_AGAIN)
    catalog.queue.add([two], "chosen", Choices(frozenset({"style", "tags"})))

    taken = {work.artwork_id: work.choices for work in catalog.queue.take(5)}
    assert taken[one] == Choices(
        frozenset({"details", "style"}), again=frozenset({"details"})
    )
    assert taken[two] == Choices(frozenset({"style", "tags"}))


def test_what_waits_to_be_curated_again_in_full_wins(tmp_path: Path) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png"])
    one = _id(catalog, "A/1.png")

    catalog.queue.add([one], "chosen", Choices(frozenset({"style"})))
    catalog.queue.add([one], "first")

    [work] = catalog.queue.take(5)
    assert work.choices == EVERYTHING


def test_only_the_chosen_parts_change(tmp_path: Path) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png"])
    one = _id(catalog, "A/1.png")

    catalog.save_curation(one, MATCH, choices=ONLY_STYLE)

    record = catalog.get(one)
    assert (record.title, record.artist, record.style) == ("1", None, "Pointillism")


def test_tags_and_collections_change_only_when_chosen(tmp_path: Path) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png", "A/2.png"])
    one, two = _id(catalog, "A/1.png"), _id(catalog, "A/2.png")
    tagged = Curation(
        "curated",
        "Tagged.",
        tags={"harbour": CURATOR},
        collections={"Guest Room": CURATOR},
    )

    catalog.save_curation(one, tagged, choices=ONLY_STYLE)
    catalog.save_curation(two, tagged, choices=Choices(frozenset({"collections"})))

    assert (catalog.get(one).tags, catalog.get(one).collections) == ((), ())
    assert (catalog.get(two).tags, catalog.get(two).collections) == (
        (),
        ("Guest Room",),
    )


def test_only_what_is_missing_fills_in_empty_values(tmp_path: Path) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png"])
    one = _id(catalog, "A/1.png")
    styled = Curation(
        "unable-to-match", "No match.", fields={"style": ("Impressionism", CURATOR)}
    )
    catalog.save_curation(one, styled)

    catalog.save_curation(one, MATCH, choices=chosen(["details", "style"], again=False))

    record = catalog.get(one)
    assert (record.title, record.artist, record.style) == (
        "1",
        "Paul Signac",
        "Impressionism",
    )


def test_all_again_keeps_what_a_source_gave_without_a_new_match(
    tmp_path: Path,
) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png"])
    one = _id(catalog, "A/1.png")
    from_museum = Curation(
        "curated", "Found it.", fields={"style": ("Pointillism", MUSEUM)}
    )
    catalog.save_curation(one, from_museum)
    no_match = Curation(
        "unable-to-match", "No match.", fields={"style": ("Impressionism", CURATOR)}
    )

    catalog.save_curation(one, no_match, choices=EVERYTHING)

    assert catalog.get(one).style == "Pointillism"


def test_a_new_run_without_a_match_keeps_the_earlier_match(tmp_path: Path) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png"])
    one = _id(catalog, "A/1.png")
    catalog.save_curation(one, MATCH)
    tried = "Searched the museum for “La Rochelle”; no result was the same work."

    catalog.save_curation(one, Curation("unable-to-match", tried))

    record = catalog.get(one)
    assert (record.title, record.artist) == ("La Rochelle", "Paul Signac")
    assert record.curation_status == "curated"
    assert record.curators_notes == tried


def test_a_work_keeps_its_match_also_after_waiting_in_the_queue(
    tmp_path: Path,
) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png"])
    one = _id(catalog, "A/1.png")
    catalog.save_curation(one, MATCH)
    catalog.queue.add([one], "chosen", EVERYTHING)
    catalog.queue.add([one], "first")
    assert catalog.get(one).curation_status == "waiting"

    catalog.save_curation(one, Curation("unable-to-match", "No match now."))

    assert catalog.get(one).curation_status == "curated"


def test_a_checked_work_keeps_what_the_user_filled_in_and_without_a_match_stays(
    tmp_path: Path,
) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png", "A/2.png"])
    one, two = _id(catalog, "A/1.png"), _id(catalog, "A/2.png")
    for artwork in (one, two):
        catalog.save_edit(artwork, ArtworkEdit({"title": "Harbour"}))
    catalog.queue.add([one, two], "chosen", EVERYTHING)

    catalog.save_curation(one, MATCH)
    catalog.save_curation(two, Curation("unable-to-match", "No match."))

    matched, unmatched = catalog.get(one), catalog.get(two)
    assert (matched.title, matched.artist) == ("Harbour", "Paul Signac")
    assert matched.curation_status == "curated"
    assert unmatched.curation_status == "checked-by-you"


def test_a_run_without_the_details_keeps_the_status(tmp_path: Path) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png"])
    one = _id(catalog, "A/1.png")
    only_collections = Choices(frozenset({"collections"}))
    catalog.queue.add([one], "chosen", only_collections)
    chose = Curation(
        "unable-to-match", "Chose a collection.", collections={"Guest Room": CURATOR}
    )

    catalog.save_curation(one, chose, choices=only_collections)

    record = catalog.get(one)
    assert record.curation_status == "not-curated"
    assert record.collections == ("Guest Room",)


def test_all_again_replaces_the_curators_tags_when_it_chooses_new_ones(
    tmp_path: Path,
) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png", "A/2.png"])
    one, two = _id(catalog, "A/1.png"), _id(catalog, "A/2.png")
    first = Curation("curated", "Tagged.", tags={"harbour": CURATOR, "boats": CURATOR})
    for artwork in (one, two):
        catalog.save_curation(artwork, first)
    tags_again = chosen(["tags"], again=True)

    catalog.save_curation(
        one,
        Curation("curated", "Evening.", tags={"evening": CURATOR}),
        choices=tags_again,
    )
    catalog.save_curation(two, Curation("curated", "None fit."), choices=tags_again)

    assert catalog.get(one).tags == ("evening",)
    assert catalog.get(two).tags == ("harbour", "boats")


def test_a_tag_that_the_curator_may_not_use_any_more_stays(tmp_path: Path) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png"])
    one = _id(catalog, "A/1.png")
    catalog.save_curation(
        one, Curation("curated", "Tagged.", tags={"harbour": CURATOR, "boats": CURATOR})
    )
    catalog.lists.describe("tag", "harbour", curator_may_use=False)

    catalog.save_curation(
        one,
        Curation("curated", "Evening.", tags={"evening": CURATOR}),
        choices=chosen(["tags"], again=True),
    )

    assert catalog.get(one).tags == ("harbour", "evening")


def give_up(catalog: Catalog, reason: ToldCode) -> None:
    """Fail the one work that waits until the Curator gives up on it."""
    for _ in range(3):
        [work] = catalog.queue.take(1)
        catalog.queue.failed(work.artwork_id, reason)


def test_a_work_that_the_curator_gives_up_on_keeps_its_earlier_match_and_notes(
    tmp_path: Path,
) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png"])
    one = _id(catalog, "A/1.png")
    catalog.save_curation(one, MATCH)
    catalog.queue.add([one], "chosen", EVERYTHING)

    give_up(catalog, told("gave-up-after-time"))

    record = catalog.get(one)
    assert (record.curation_status, record.title) == ("curated", "La Rochelle")
    assert record.curators_notes == MATCH.notes
    assert record.artwalls_notes == (told("gave-up-after-time"),)


def test_why_the_curator_gave_up_stands_below_the_notes_until_a_run_succeeds(
    tmp_path: Path,
) -> None:
    """Only the latest time counts, and all that Artwall told about the run before it
    stays."""
    catalog = art_catalog(tmp_path, ["A/1.png"])
    one = _id(catalog, "A/1.png")
    unconfirmed = told("match-without-picture", source="Museum")
    found = replace(MATCH, artwalls_notes=(unconfirmed,), match_not_confirmed=True)
    catalog.save_curation(one, found)
    for reason in (told("gave-up-after-time"), told("gave-up-after-errors")):
        catalog.queue.add([one], "chosen", EVERYTHING)
        give_up(catalog, reason)

    given_up = catalog.get(one)
    assert given_up.curators_notes == MATCH.notes
    assert given_up.artwalls_notes == (unconfirmed, told("gave-up-after-errors"))

    catalog.queue.add([one], "chosen", EVERYTHING)
    assert catalog.get(one).artwalls_notes == given_up.artwalls_notes
    catalog.save_curation(one, Curation("curated", "Found it again."))

    again = catalog.get(one)
    assert (again.curators_notes, again.artwalls_notes) == ("Found it again.", ())


def test_the_first_run_curates_in_full_what_waits_for_less(tmp_path: Path) -> None:
    catalog = art_catalog(tmp_path, ["A/1.png", "A/2.png"])
    one = _id(catalog, "A/1.png")
    catalog.queue.add([one], "chosen", ONLY_STYLE)

    catalog.queue.start_run()

    assert [work.choices for work in catalog.queue.take(5)] == [EVERYTHING] * 2


def _mixed(tmp_path: Path) -> Catalog:
    """Art in A, of which the user checked one, and other pictures in B."""
    catalog = art_catalog(tmp_path, ["A/1.png", "A/2.png", "A/3.png", "B/1.png"])
    catalog.folder_marks.mark("B", "other")
    catalog.save_edit(_id(catalog, "A/3.png"), ArtworkEdit({"title": "Mine"}))
    return catalog


def test_choosing_the_works_on_the_wall_tells_how_many_will_be_curated(
    tmp_path: Path,
) -> None:
    catalog = _mixed(tmp_path)

    everything = catalog.queue.selection(NO_FILTERS)
    in_a = catalog.queue.selection(ActiveFilters(folders=["A"]))

    assert everything == Selection(works=4, art=3, checked=1)
    assert in_a == Selection(works=3, art=3, checked=1)


def test_only_art_is_queued_after_what_to_curate_again_and_not_what_was_checked(
    tmp_path: Path,
) -> None:
    catalog = _mixed(tmp_path)
    catalog.queue.start_run()
    catalog.queue.add([_id(catalog, "A/2.png")], "first")

    added = catalog.queue.add_selection(NO_FILTERS, ONLY_STYLE, checked=False)

    assert added == 2
    taken = catalog.queue.take(5)
    paths = [catalog.get(work.artwork_id).relative_path for work in taken]
    assert paths == ["A/2.png", "A/1.png"]
    assert taken[1].choices == EVERYTHING


def test_works_that_the_user_checked_are_queued_when_they_ask(
    tmp_path: Path,
) -> None:
    catalog = _mixed(tmp_path)

    added = catalog.queue.add_selection(
        ActiveFilters(folders=["A"]), ONLY_STYLE, checked=True
    )

    assert added == 3
    taken = catalog.queue.take(5)
    assert [catalog.get(work.artwork_id).relative_path for work in taken] == [
        "A/1.png",
        "A/2.png",
        "A/3.png",
    ]
    assert {work.choices for work in taken} == {ONLY_STYLE}
