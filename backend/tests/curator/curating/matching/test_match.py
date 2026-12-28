"""Curating one artwork: a match with a result that a source returned, or none."""

from __future__ import annotations

from fastapi.testclient import TestClient

from artwall.core.codes import told
from support.curating import MUSEUM_LINK, curated, details, saving, searching
from support.scripted_model import Script


def museum_origin(work: int) -> dict[str, str]:
    return {"type": "source", "name": "Museum 1", "link": MUSEUM_LINK.format(work)}


def test_with_a_match_the_title_artist_and_year_come_from_the_result(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    scripts.append(
        Script(
            [
                searching("Signac La Rochelle"),
                saving(
                    verdict="the same work",
                    result=0,
                    notes="The file name gives the artist and the title.",
                ),
            ]
        )
    )

    ended = curated(client, signac)

    assert ended["result"] == "curated"
    work = details(client, signac)
    assert (work["title"], work["artist"], work["year"]) == (
        "La Rochelle",
        "Paul Signac",
        1912,
    )
    assert work["curation_status"] == "curated"
    assert work["curators_notes"].startswith(
        "The file name gives the artist and the title."
    )
    for field in ("title", "artist", "year"):
        assert work["origins"][field] == museum_origin(1)
    assert (
        told("source-searched", source="Museum 1", words="Signac La Rochelle")
        in work["curator_steps"]
    )


def test_without_a_match_the_details_stay_and_the_candidates_are_kept(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    scripts.append(
        Script(
            [
                searching("Signac La Rochelle"),
                saving(
                    verdict="no clear match",
                    considered=[
                        (0, "Same place, other boats"),
                        (1, "Seen from the sea"),
                    ],
                    notes="Signac painted La Rochelle many times.",
                ),
            ]
        )
    )

    ended = curated(client, signac)

    assert ended == {
        "result": "unable-to-match",
        "message": "Unable to match. The notes say why.",
    }
    work = details(client, signac)
    assert (work["title"], work["artist"], work["year"]) == (
        "Paul Signac La Rochelle",
        None,
        None,
    )
    assert work["origins"]["title"] == {"type": "file"}
    assert work["curation_status"] == "unable-to-match"
    assert work["curators_notes"] == "Signac painted La Rochelle many times."
    assert [
        (one["title"], one["source"], one["link"], one["why"])
        for one in work["curator_candidates"]
    ] == [
        ("La Rochelle", "Museum 1", MUSEUM_LINK.format(1), "Same place, other boats"),
        (
            "Entrance to the Port of La Rochelle",
            "Museum 1",
            MUSEUM_LINK.format(2),
            "Seen from the sea",
        ),
    ]
    assert work["curator_candidates"][0]["artist"] == "Paul Signac"
    assert work["curator_candidates"][0]["year"] == 1912


def test_a_match_without_its_result_is_refused_and_the_earlier_save_stays(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    """A model that saves again, for the tags say, can forget to repeat the result."""
    script = Script(
        [
            searching("Signac La Rochelle"),
            saving(verdict="the same work", result=0),
            saving(verdict="the same work", tags=["boats"]),
        ]
    )
    scripts.append(script)

    curated(client, signac)

    assert script.answers[2]["problem"] == (
        "Give the reference of the result that is the same work as result. Without one,"
        " say “no clear match”."
    )
    work = details(client, signac)
    assert (work["title"], work["artist"], work["year"]) == (
        "La Rochelle",
        "Paul Signac",
        1912,
    )
    assert work["tags"] == ["harbour"]
