"""What the Curator hears when it lists the works of an artist."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.saving.choices import chosen
from artwall.curator import workbench
from artwall.curator.exceptions import CouldNotError
from artwall.curator.steps import UNREADABLE, artist_not_listed
from artwall.curator.tools import artist_works, compared
from support.by_artist import (
    ARTIST,
    RIGHT_TITLE,
    give_sisleys,
    listing,
    looking,
    saving_listed,
)
from support.curating import CHOSEN, curated, details, saving, searching, start
from support.curator_runs import artwork_id
from support.fake_source import Museum
from support.fake_wikiart import BY_ARTIST, WikiArt, painting
from support.fake_wikidata import Wikidata
from support.lookup_requests import add_museum
from support.paintings import as_file, brushwork
from support.queue_requests import queue_until
from support.scripted_model import Script, Turn
from support.wikiart_requests import give_keys

pytestmark = pytest.mark.usefixtures("nothing_to_go_by")


@pytest.fixture
def unreadable(monkeypatch: pytest.MonkeyPatch) -> None:
    """The picture of the user's work cannot be read."""

    async def fails(*_: object) -> None:
        raise CouldNotError(artist_not_listed, UNREADABLE)

    monkeypatch.setattr(compared, "picture_of", fails)


@pytest.mark.usefixtures("unreadable")
def test_without_a_picture_it_gets_the_works_in_pages(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    give_sisleys(wikidata, 60)
    script = Script([listing(), listing(page=2), saving()])
    scripts.append(script)

    curated(client, winter)

    first, second, _ = script.answers
    assert first["sources"] == [{"source": "Wikidata", "works": 60}]
    assert (len(first["works"]), first["page"], first["pages"]) == (50, 1, 2)
    assert (len(second["works"]), second["page"]) == (10, 2)
    work = first["works"][0]
    assert (work["title"], work["artist"], work["year"]) == ("Snow 0", ARTIST, 1878)
    assert work["source"] == "Wikidata"
    assert not any("FilePath" in path for path in paths(wikidata))


def paths(wikidata: Wikidata) -> list[str]:
    return [one["path"] for one in wikidata.requests]


def test_a_source_that_cannot_list_and_an_unknown_artist_are_told(
    client: TestClient, scripts: list[Script], winter: str, museum: Museum
) -> None:
    add_museum(client, museum, name="My museum")
    script = Script([listing("Nobody"), saving()])
    scripts.append(script)

    curated(client, winter)

    assert script.answers[0]["sources"] == [
        {"source": "Wikidata", "problem": "It does not know an artist with this name."},
        {"source": "My museum", "problem": "It cannot list works by artist."},
    ]
    assert script.answers[0]["works"] == []
    assert museum.requests == []


def test_works_without_a_picture_are_counted(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    for number in (1, 2):
        del wikidata.items[f"Q{9_000 + number}"]["claims"]["P18"]
    script = Script([listing(like=winter), saving()])
    scripts.append(script)

    curated(client, winter)

    pictures = script.answers[0]["pictures"]
    assert pictures["works_without_a_picture"] == 2
    assert pictures["compared"] + pictures["left"] == 18


def test_when_time_runs_out_it_hears_how_much_is_left_and_can_go_on(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    wikidata: Wikidata,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(artist_works, "COMPARE_SECONDS", 0.0)

    def with_time(script: Script) -> list[tuple[str, dict[str, object]]]:
        monkeypatch.setattr(artist_works, "COMPARE_SECONDS", 20.0)
        return [("list_artist_works", {"artist": ARTIST, "like": winter})]

    script = Script([listing(like=winter), with_time, saving()])
    scripts.append(script)

    curated(client, winter)

    first, second, _ = script.answers
    assert first["pictures"]["left"] > 0
    assert first["pictures"]["time_to_go_on"] is True
    assert "no time to compare the rest" in first["next"]
    assert "to go on" in first["next"]
    assert second["pictures"]["compared"] > first["pictures"]["compared"]
    assert second["works"][0]["title"] == RIGHT_TITLE


def test_near_the_end_of_the_task_it_is_told_to_decide(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Asking again would only end the task without saving anything."""
    monkeypatch.setattr(artist_works, "COMPARE_SECONDS", 0.0)
    monkeypatch.setattr(workbench, "SECONDS_TO_DECIDE", 10_000.0)
    script = Script([listing(like=winter), saving()])
    scripts.append(script)

    curated(client, winter)

    told = script.answers[0]["pictures"]
    assert told["left"] > 0
    assert told["time_to_go_on"] is False
    assert "Decide with" in script.answers[0]["next"]


@pytest.mark.usefixtures("unreadable")
def test_every_page_of_a_long_list_can_still_be_saved_from(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    give_sisleys(wikidata, 1_400)

    def first_of_all(script: Script) -> list[tuple[str, dict[str, object]]]:
        reference = script.answers[0]["works"][0]["reference"]
        why = f"{reference}: Another place"
        given = {"verdict": "no clear match", "notes": "None.", **CHOSEN}
        return [("save_details", {**given, "considered": [why]})]

    pages: Turn = [
        ("list_artist_works", {"artist": ARTIST, "page": page}) for page in range(2, 29)
    ]
    script = Script([listing(), pages, first_of_all])
    scripts.append(script)

    curated(client, winter)

    assert "saved" in script.answers[-1]


def test_wikiart_is_asked_for_an_artist_that_the_others_were_asked_for(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    wikiart: WikiArt,
    wikidata: Wikidata,
) -> None:
    only_in_wikiart(client, wikiart, wikidata)
    script = Script([listing("Somebody"), listing(where="wikiart"), saving()])
    scripts.append(script)

    curated(client, winter)

    assert "“sources” as where first" in script.answers[1]["problem"]


def test_it_compares_with_art_only(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    items = client.get("/api/art", params={"limit": 100}).json()["items"]
    [cat] = [one["id"] for one in items if "neon" in one["filename"]]
    script = Script([listing(like=cat), saving()])
    scripts.append(script)

    curated(client, winter)

    assert script.answers[0] == {"problem": "There is no work of art with this ID."}


def only_in_wikiart(client: TestClient, wikiart: WikiArt, wikidata: Wikidata) -> None:
    """Have only WikiArt know the artist, with 70 works."""
    give_keys(client)
    wikidata.items = {}
    wikiart.paintings = [
        painting(number, f"Snow {number}", ARTIST, 1878) for number in range(70)
    ]
    wikiart.pictures = {
        one["id"]: as_file(brushwork(number))
        for number, one in enumerate(wikiart.paintings)
    }


def test_wikiart_is_asked_after_the_others(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    wikiart: WikiArt,
    wikidata: Wikidata,
) -> None:
    only_in_wikiart(client, wikiart, wikidata)
    client.put("/api/sources/wikiart", json={"per_minute": 6_000, "at_once": 3})
    script = Script(
        [
            searching("Sisley Winter Landscape"),
            listing(like=winter, where="wikiart"),
            listing(like=winter),
            listing(like=winter, where="wikiart"),
            looking(winter),
            saving_listed(),
        ]
    )
    scripts.append(script)

    assert curated(client, winter)["result"] == "curated"

    assert "“sources” as where first" in script.answers[1]["problem"]
    after = details(client, winter)
    assert after["title"] == RIGHT_TITLE
    assert after["origins"]["title"]["name"] == "WikiArt"
    assert len(wikiart.asked_for(BY_ARTIST)) == 2


def test_asking_both_at_once_does_not_get_around_that(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    wikiart: WikiArt,
    wikidata: Wikidata,
) -> None:
    only_in_wikiart(client, wikiart, wikidata)
    both: Turn = [
        ("list_artist_works", {"artist": ARTIST, "where": "wikiart"}),
        ("list_artist_works", {"artist": ARTIST}),
    ]
    scripts.append(Script([both, saving()]))

    curated(client, winter)

    assert wikiart.asked == ["login"]


def test_without_wikiart_the_curator_does_not_hear_of_its_list(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    script = Script([saving()])
    scripts.append(script)

    curated(client, winter)

    assert "wikiart" not in str(script.parameters).lower()
    assert "wikiart" not in str(script.instructions[0]).lower()


def test_a_work_waits_when_the_hour_ends_during_a_list(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    wikiart: WikiArt,
    wikidata: Wikidata,
) -> None:
    """The pages that it got are kept for when it goes on."""
    only_in_wikiart(client, wikiart, wikidata)
    limits = {"per_minute": 6_000, "per_hour": 3}  # Keys, a search, and a page.
    assert client.put("/api/sources/wikiart", json=limits).status_code == 200
    asking = [listing(like=winter), listing(like=winter, where="wikiart")]
    scripts.append(Script(list(asking)))

    start(client, winter)
    queue_until(client, lambda one: one["wikiart"] is not None)

    assert details(client, winter)["curation_status"] == "waiting"
    assert len(wikiart.asked_for(BY_ARTIST)) == 1

    scripts.append(Script([*asking, looking(winter), saving_listed()]))
    limits["per_hour"] = 400
    assert client.put("/api/sources/wikiart", json=limits).status_code == 200
    queue_until(client, lambda one: one["counts"]["waiting"] == 0)

    assert details(client, winter)["title"] == RIGHT_TITLE
    assert len(wikiart.asked_for(BY_ARTIST)) == 2


def test_choosing_from_the_lists_only_does_not_list_works(
    client: TestClient, scripts: list[Script]
) -> None:
    plain = artwork_id(client, "Plain.jpg")
    script = Script([saving()])
    scripts.append(script)

    curated(client, plain, chosen(["tags"], again=True))

    assert "list_artist_works" not in script.offered[0]
