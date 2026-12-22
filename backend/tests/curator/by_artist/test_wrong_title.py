"""A work with the right artist and a wrong title, which the Curator recognizes by its
picture among the artist's works."""

from __future__ import annotations

from dataclasses import replace
from urllib.parse import quote

from fastapi.testclient import TestClient

from artwall.catalog.choices import chosen
from artwall.curator.curating.matching.titles import COMPARED
from artwall.curator.curator import PICTURES_OFF
from artwall.curator.store import ModelStore
from artwall.curator.trial import Line, TrialResult
from support.by_artist import (
    ARTIST,
    RIGHT,
    RIGHT_TITLE,
    SISLEY,
    WRONG_TITLE,
    listed,
    listing,
    looking,
    saving_listed,
)
from support.curating import curated, details, saving, searching
from support.fake_wikidata import Wikidata, item_id, name, work
from support.giving_up import without_pictures
from support.scripted_model import Calls, Script

LOOK_FIRST = "Look at both pictures first"


def test_it_is_found_by_its_picture(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    script = Script(
        [
            searching("Sisley Winter Landscape"),
            listing(like=winter),
            looking(winter),
            saving_listed(winter),
        ]
    )
    scripts.append(script)

    assert curated(client, winter)["result"] == "curated"

    answer = script.answers[1]
    assert [one["title"] for one in answer["works"]][0] == RIGHT_TITLE
    # The rest of the 20 was not needed any more.
    assert len(answer["works"]) == RIGHT + 1
    assert answer["pictures"]["left"] == 20 - (RIGHT + 1)
    assert "save it now" in answer["pictures"]["next"]
    assert answer["works"][0]["closeness"] > answer["works"][1]["closeness"]
    after = details(client, winter)
    assert (after["title"], after["artist"], after["year"]) == (
        RIGHT_TITLE,
        ARTIST,
        1878,
    )
    assert after["origins"]["title"] == {
        "type": "source",
        "name": "Wikidata",
        "link": f"{wikidata.base}/wiki/Q{9_000 + RIGHT}",
    }
    assert after["curators_notes"] == (
        f"The file calls it “{details_before(WRONG_TITLE)}”, but the picture is"
        f" “{RIGHT_TITLE}”. The pictures are the same."
    )
    assert f"Looked through 20 works by {ARTIST} in Wikidata" in after["curator_steps"]


def details_before(file_name: str) -> str:
    """Return the title that Artwall reads from a file name."""
    return file_name.replace(" - ", " ")


def test_when_the_closest_is_another_work_it_goes_on_with_the_rest(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    script = Script(
        [listing(like=winter), looking(winter), listing(like=winter), saving(winter)]
    )
    scripts.append(script)

    curated(client, winter)

    lists = [one for one in script.answers if isinstance(one, dict) and "works" in one]
    assert [one["pictures"]["compared"] for one in lists] == [RIGHT + 1, 20]
    assert "next" not in lists[1]["pictures"]
    steps = "\n".join(details(client, winter)["curator_steps"])
    assert (
        f"Compared the picture with {RIGHT + 1} others, and recognized the work"
        in steps
    )


def test_a_match_with_another_title_needs_a_look_at_both_pictures(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    script = Script(
        [
            listing(like=winter),
            saving_listed(winter),
            [("look_at_picture", {"id": winter})],
            saving_listed(winter),
        ]
    )
    scripts.append(script)

    curated(client, winter)

    refused = [one for one in script.answers if "problem" in one]
    assert len(refused) == 2
    assert LOOK_FIRST in refused[0]["problem"]
    assert details(client, winter)["title"] != RIGHT_TITLE


def test_asking_for_the_pictures_while_saving_is_no_look(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    """The model has not seen them when it says that they are the same."""

    def at_once(script: Script) -> Calls:
        look, save = looking(winter), saving_listed(winter)
        assert callable(look) and callable(save)
        return [*look(script), *save(script)]

    script = Script([listing(like=winter), at_once])
    scripts.append(script)

    curated(client, winter)

    assert LOOK_FIRST in script.answers[-1]["problem"]


def test_pictures_that_never_reached_the_model_are_no_look(
    client: TestClient, scripts: list[Script], winter: str, model: ModelStore
) -> None:
    """A program that fails after it looked gives the model no pictures."""
    lines = tuple(
        Line(one, passed=True) for one in ("answers", "tools", "pictures", "steps")
    )
    model.change(lambda one: replace(one, test=TrialResult(lines)))
    program = (
        f"found = await list_artist_works(artist='{ARTIST}', like='{winter}')\n"
        "reference = found['works'][0]['reference']\n"
        f"await look_at_picture(id='{winter}')\n"
        "await look_at_found_picture(reference=reference)\n"
    )
    save = (
        f"await save_details(id='{winter}', verdict='the same work',"
        " result=reference, notes='The same.',"
        " style='Impressionism')"
    )
    script = Script([f"{program}raise ValueError('oops')", save, save])
    scripts.append(script)

    curated(client, winter)

    assert details(client, winter)["title"] != RIGHT_TITLE


def test_a_program_can_look_and_a_next_one_save(
    client: TestClient, scripts: list[Script], winter: str, model: ModelStore
) -> None:
    lines = tuple(
        Line(one, passed=True) for one in ("answers", "tools", "pictures", "steps")
    )
    model.change(lambda one: replace(one, test=TrialResult(lines)))
    look = (
        f"found = await list_artist_works(artist='{ARTIST}', like='{winter}')\n"
        "reference = found['works'][0]['reference']\n"
        f"await look_at_picture(id='{winter}')\n"
        "await look_at_found_picture(reference=reference)"
    )
    save = (
        f"await save_details(id='{winter}', verdict='the same work',"
        " result=reference, notes='The same.',"
        " style='Impressionism')"
    )
    scripts.append(Script([look, save]))

    curated(client, winter)

    assert details(client, winter)["title"] == RIGHT_TITLE


def test_looking_at_another_result_does_not_count(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    script = Script(
        [listing(like=winter), looking(winter, 1), saving_listed(winter, 0)]
    )
    scripts.append(script)

    curated(client, winter)

    assert LOOK_FIRST in script.answers[-1]["problem"]


def test_a_model_that_sees_no_pictures_can_save_a_recognized_one(
    client: TestClient, scripts: list[Script], winter: str, model: ModelStore
) -> None:
    without_pictures(model)
    script = Script([listing(like=winter), saving_listed(winter, notes="Found it.")])
    scripts.append(script)

    assert curated(client, winter)["result"] == "curated"

    assert "save it now" in script.answers[0]["pictures"]["next"]
    assert script.pictures == []
    after = details(client, winter)
    assert after["title"] == RIGHT_TITLE
    assert after["curators_notes"] == (
        f"The file calls it “{details_before(WRONG_TITLE)}”, but the picture is"
        f" “{RIGHT_TITLE}”. {COMPARED} Found it."
    )
    assert PICTURES_OFF in after["curator_steps"]


def test_the_same_picture_by_another_artist_is_no_match(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    model: ModelStore,
    wikidata: Wikidata,
) -> None:
    without_pictures(model)
    wikidata.items[SISLEY] = name("Alfred Stevens")
    script = Script([listing("Alfred Stevens", like=winter), saving_listed(winter)])
    scripts.append(script)

    curated(client, winter)

    assert script.answers[0]["works"][0]["same_picture"] is True
    assert "You do not see pictures" in script.answers[1]["problem"]
    assert details(client, winter)["title"] == details_before(WRONG_TITLE)


def test_a_model_that_sees_no_pictures_leaves_it_unmatched_with_the_closest(
    client: TestClient, scripts: list[Script], winter: str, model: ModelStore
) -> None:
    without_pictures(model)

    def considering(script: Script) -> Calls:
        turn = saving(winter, notes="One looks the same.")
        assert callable(turn)
        [(tool, given)] = turn(script)
        why = {"result": listed(script), "why": "Its picture is very close"}
        return [(tool, {**given, "considered": [why]})]

    script = Script(
        [
            listing(like=winter),
            # The second is by the artist too, but it is not the same picture.
            saving_listed(winter, 1),
            # The first time it is told that Artwall recognized the first.
            considering,
            considering,
        ]
    )
    scripts.append(script)

    assert curated(client, winter)["result"] == "unable-to-match"

    assert "You do not see pictures" in script.answers[1]["problem"]
    assert "no clear match" in script.answers[1]["problem"]
    assert script.pictures == []
    after = details(client, winter)
    assert after["title"] == details_before(WRONG_TITLE)
    candidates = client.post("/api/lookup/considered", json={"id": winter}).json()
    assert RIGHT_TITLE in str(candidates)


def test_a_search_can_recognize_the_work_in_what_it_finds(
    client: TestClient, scripts: list[Script], winter: str, model: ModelStore
) -> None:
    """Then the artist's works need not be compared at all."""
    without_pictures(model)

    script = Script(
        [
            [("search_sources", {"words": RIGHT_TITLE, "like": winter})],
            saving(winter, verdict="the same work", result=0),
        ]
    )
    scripts.append(script)

    assert curated(client, winter)["result"] == "curated"

    [source] = script.answers[0]["sources"]
    # Snow 17 is found as well.
    assert ["same_picture" in one for one in source["results"]] == [True, False]
    after = details(client, winter)
    assert after["title"] == RIGHT_TITLE
    assert "Recognized the work in a picture from Wikidata" in after["curator_steps"]


def test_a_title_in_another_language_that_wikidata_knows_needs_no_look(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    """Wikidata finds a work by its title in any language, and then the title is
    the same, although Artwall shows it in English."""
    wikidata.items["Q77"] = work(
        {"en": "Louveciennes in the Cold", "nl": "Winter Landscape"},
        P170=[item_id("Q175130")],
    )
    scripts.append(
        Script(
            [
                searching("Winter Landscape"),
                saving(winter, verdict="the same work", result=0),
            ]
        )
    )

    assert curated(client, winter)["result"] == "curated"
    assert details(client, winter)["title"] == "Louveciennes in the Cold"


def test_words_in_a_description_do_not_make_the_title_the_same(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    wikidata.items["Q77"] = work(
        {"en": "The Flood"}, description="winter landscape by Alfred Sisley"
    )
    script = Script(
        [
            searching("Winter Landscape Sisley"),
            saving(winter, verdict="the same work", result=0),
        ]
    )
    scripts.append(script)

    curated(client, winter)

    assert LOOK_FIRST in script.answers[-1]["problem"]


def test_a_longer_title_of_the_source_needs_a_look_and_is_told(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    longer = "Winter Landscape near the Village of Louveciennes"
    wikidata.items[f"Q{9_000 + RIGHT}"]["labels"]["en"]["value"] = longer
    script = Script(
        [
            listing(like=winter),
            saving_listed(winter),
            looking(winter),
            saving_listed(winter),
        ]
    )
    scripts.append(script)

    assert curated(client, winter)["result"] == "curated"

    assert "says more than the file's" in script.answers[1]["problem"]
    after = details(client, winter)
    assert after["title"] == longer
    assert after["curators_notes"].startswith(
        f"The file calls it “{details_before(WRONG_TITLE)}”, and its full title is"
        f" “{longer}”."
    )


def test_a_title_of_the_user_stays_and_the_notes_do_not_say_otherwise(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    address = f"/api/art/{quote(winter, safe='')}"
    assert client.patch(address, json={"title": "My winter"}).status_code == 200
    scripts.append(
        Script([listing(like=winter), looking(winter), saving_listed(winter)])
    )

    curated(client, winter)

    after = details(client, winter)
    assert (after["title"], after["year"]) == ("My winter", 1878)
    assert after["curators_notes"] == "The pictures are the same."


def test_filling_in_only_what_is_missing_keeps_the_title(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    scripts.append(
        Script([listing(like=winter), looking(winter), saving_listed(winter)])
    )

    curated(client, winter, chosen(["details"], again=False))

    after = details(client, winter)
    assert after["title"] == details_before(WRONG_TITLE)
    assert after["year"] == 1878
    assert after["curators_notes"] == "The pictures are the same."


def test_long_notes_still_fit_with_what_the_file_calls_it(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    notes = ("word " * 120).strip()
    scripts.append(
        Script(
            [
                listing(like=winter),
                looking(winter),
                saving_listed(winter, notes=notes),
            ]
        )
    )

    curated(client, winter)

    kept = details(client, winter)["curators_notes"]
    told = f"The file calls it “{details_before(WRONG_TITLE)}”, but the picture is"
    assert kept.startswith(f"{told} “{RIGHT_TITLE}”. word word")
    assert kept.endswith("word…")
    assert len(kept) <= 600


def test_a_very_long_title_leaves_room_for_the_notes(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    long = "Snow on the Road to Louveciennes " * 20
    wikidata.items[f"Q{9_000 + RIGHT}"]["labels"]["en"]["value"] = long
    save = saving_listed(winter, notes="The pictures are the same. " * 30)
    scripts.append(Script([listing(like=winter), looking(winter), save]))

    curated(client, winter)

    kept = details(client, winter)["curators_notes"]
    assert "but the picture is “Snow on the Road" in kept
    assert "…”. The pictures are the same." in kept
    assert kept.endswith("The pictures are the same.")
    assert len(kept) <= 600


def test_the_goal_says_that_a_title_can_be_wrong(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    script = Script([saving(winter)])
    scripts.append(script)

    curated(client, winter)

    told = str(script.instructions[0])
    assert "correcting them is part of your work" in told
    assert "never by itself a reason to dismiss a result" in told
    assert "list_artist_works" in told
    assert "list_artist_works" in script.offered[0]
