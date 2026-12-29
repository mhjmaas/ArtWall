"""The year of a work whose match names none: it stays, or it comes from another result
of the task that is surely the same work."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.saving.choices import chosen
from artwall.curator.tools import details as details_tools
from artwall.lookup.sources.source import Limits
from support.asking_again import then
from support.by_artist import ARTIST, RIGHT, WRONG_TITLE, searching_like
from support.client import rescan
from support.curating import curated, details, edit, looking_at, saving
from support.curator_runs import artwork_id
from support.fake_source import Museum
from support.fake_wikiart import DETAILS, WikiArt, painting
from support.paintings import as_file, brushwork
from support.scripted_model import Script
from support.wikiart_requests import give_keys

MUSEUM_LINK = "https://museum.example/works/{}"
TITLE = "Winter Landscape"
# The first is the match, which names no year.
MATCH: dict[str, Any] = {
    "id": 1,
    "title": TITLE,
    "artist_title": ARTIST,
    "date_start": None,
    "image_id": "right",
}


def another(number: int = 2, year: int | None = 1874, **other: Any) -> dict[str, Any]:
    """Another result with the same work."""
    return {**MATCH, "id": number, "date_start": year, **other}


def matched(
    client: TestClient,
    scripts: list[Script],
    artwork: str,
    museum: Museum,
    *others: dict[str, Any],
    match: dict[str, Any] = MATCH,
    words: str = TITLE,
) -> Script:
    """Have the Curator save the first result as the match, and return what it did."""
    museum.answers["/search"] = {"data": [match, *others]}
    script = Script(
        [
            searching_like(artwork, words),
            looking_at(artwork),
            saving(verdict="the same work", result=0, notes="The same."),
        ]
    )
    scripts.append(script)
    assert curated(client, artwork)["result"] == "curated"
    return script


def test_the_year_comes_from_another_result_with_its_own_origin(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    script = matched(client, scripts, winter, museum_only, another())

    after = details(client, winter)
    assert after["year"] == 1874
    assert after["origins"]["year"] == {
        "type": "source",
        "name": "Museum",
        "link": MUSEUM_LINK.format(2),
    }
    assert after["origins"]["title"]["link"] == MUSEUM_LINK.format(1)
    [told] = script.answers[-1]["changed"]
    assert "1874" in told
    assert "Museum" in told


@pytest.mark.parametrize(
    "others",
    [
        [another(artist_title="Alfred Stevens")],
        [another(artist_title=f"After {ARTIST}")],
        [another(artist_title=None)],
        [another(title="Snow at Marly")],
        [another(title=f"Study for {TITLE}")],
        [another(title=f"{TITLE} 2")],
        [another(image_id="none")],
        [another(image_id=None)],
        [another(), another(3, 1876)],
        [another(year=None)],
        [],
    ],
    ids=[
        "another artist",
        "a copy",
        "no artist",
        "another title",
        "a study",
        "another number",
        "not recognized",
        "no picture",
        "two years",
        "no year either",
        "no other",
    ],
)
def test_the_year_stays_empty_when_nothing_tells_it_surely(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    museum_only: Museum,
    others: list[dict[str, Any]],
) -> None:
    script = matched(client, scripts, winter, museum_only, *others)

    after = details(client, winter)
    assert after["year"] is None
    assert after["origins"].get("year") is None
    assert "changed" not in script.answers[-1]


def test_two_results_with_the_same_year_agree(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    other_museum = another(3, artist_title="Sisley, Alfred", title=f"{TITLE} (1874)")
    matched(client, scripts, winter, museum_only, another(), other_museum)

    assert details(client, winter)["year"] == 1874


def test_the_year_of_the_match_itself_comes_first(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    match = {**MATCH, "date_start": 1873}
    matched(client, scripts, winter, museum_only, another(), match=match)

    after = details(client, winter)
    assert after["year"] == 1873
    assert after["origins"]["year"]["link"] == MUSEUM_LINK.format(1)


def test_a_year_that_the_user_cleared_stays_empty(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    edit(client, winter, {"year": 1900})
    edit(client, winter, {"year": None})

    script = matched(client, scripts, winter, museum_only, another())

    after = details(client, winter)
    assert after["year"] is None
    assert after["origins"]["year"] == {"type": "user"}
    assert "changed" not in script.answers[-1]


def test_a_year_from_the_file_stays_when_the_match_names_none(
    client: TestClient,
    scripts: list[Script],
    museum_only: Museum,
    art_root: Path,
) -> None:
    dated = art_root / "Seascapes" / f"{WRONG_TITLE} dated.jpg"
    dated.with_suffix(".json").write_text('{"year": 1900}')
    brushwork(RIGHT).resize((800, 600)).save(dated)
    rescan(client)
    artwork = artwork_id(client, dated.name)

    matched(client, scripts, artwork, museum_only, another())

    after = details(client, artwork)
    assert after["year"] == 1900
    assert after["origins"]["year"]["type"] == "file"


def test_a_year_that_the_user_filled_in_stays(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    edit(client, winter, {"year": 1900})

    matched(client, scripts, winter, museum_only, another())

    after = details(client, winter)
    assert after["year"] == 1900
    assert after["origins"]["year"] == {"type": "user"}


def test_a_year_from_an_earlier_match_stays_when_the_new_one_names_none(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    matched(client, scripts, winter, museum_only, match={**MATCH, "date_start": 1873})

    # In other words, because Artwall keeps what a source answered.
    matched(client, scripts, winter, museum_only, another(), words="Sisley winter")

    after = details(client, winter)
    assert after["year"] == 1873
    assert after["origins"]["year"]["link"] == MUSEUM_LINK.format(1)


def test_a_year_is_not_looked_for_when_only_the_style_is_asked(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    scripts.append(Script([saving()]))

    curated(client, winter, chosen(["style"], again=True))

    assert details(client, winter)["year"] is None


def wikiart_has_the_year(client: TestClient, wikiart: WikiArt, museum: Museum) -> None:
    """The museum has the match without a year, and WikiArt the work with one, whose
    details did not come with its search."""
    give_keys(client)
    [work] = wikiart.paintings = [painting(1, TITLE, ARTIST, 1874)]
    wikiart.pictures[work["id"]] = as_file(brushwork(RIGHT).resize((250, 188)))
    wikiart.broken.add(DETAILS)
    museum.answers["/search"] = {"data": [MATCH]}


def saved_after(artwork: str, change: Callable[[], None]) -> Script:
    """A model that finds both, and saves the museum's after something changed."""
    return Script(
        [
            searching_like(artwork),
            [("search_sources", {"where": "wikiart", "words": TITLE, "like": artwork})],
            looking_at(artwork),
            then(change, saving(verdict="the same work", result=0)),
        ]
    )


def test_a_year_from_wikiart_has_the_link_that_it_tells_only_later(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    museum_only: Museum,
    wikiart: WikiArt,
) -> None:
    wikiart_has_the_year(client, wikiart, museum_only)
    script = saved_after(winter, wikiart.broken.clear)
    scripts.append(script)

    assert curated(client, winter)["result"] == "curated"

    after = details(client, winter)
    assert after["year"] == 1874
    assert after["origins"]["year"] == {
        "type": "source",
        "name": "WikiArt",
        "link": f"{wikiart.base}/en/alfred-sisley/winter-landscape-1874",
    }
    assert script.answers[-1]["year_result"]["title"] == TITLE


@pytest.mark.parametrize("why", ["the hour is spent", "slow", "broken"])
def test_a_match_is_never_lost_for_the_link_of_its_year(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    museum_only: Museum,
    wikiart: WikiArt,
    monkeypatch: pytest.MonkeyPatch,
    why: str,
) -> None:
    """Then the year is saved without the link."""
    wikiart_has_the_year(client, wikiart, museum_only)

    def change() -> None:
        if why == "the hour is spent":
            wikiart.broken.clear()
            spent = {"per_minute": 6_000, "per_hour": 1}
            sources = client.app.state.curator.library.sources  # type: ignore[attr-defined]
            sources.change(
                "wikiart", lambda one: replace(one, limits=Limits(**spent, at_once=1))
            )
        elif why == "slow":
            monkeypatch.setattr(details_tools, "SECONDS_FOR_DETAILS", 0.2)
            wikiart.broken.clear()
            wikiart.busy = True  # Artwall waits seconds before it asks again.

    scripts.append(saved_after(winter, change))

    assert curated(client, winter)["result"] == "curated"

    after = details(client, winter)
    assert (after["title"], after["year"]) == (TITLE, 1874)
    assert after["origins"]["year"] == {"type": "source", "name": "WikiArt"}
