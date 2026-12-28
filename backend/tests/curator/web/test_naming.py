"""Saying what a work from the web is: what Artwall checks, what confirms the title,
and what the label tells."""

from __future__ import annotations

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from artwall.core.codes import told
from artwall.curator.model.store import ModelStore
from artwall.curator.model.trial import Line, TrialResult
from support.curating import CHOSEN, curated, details, edit
from support.fake_tavily import Tavily
from support.giving_up import without_pictures
from support.paintings import as_file, brushwork
from support.scripted_model import Calls, Script
from support.web_curating import (
    ARTIST,
    ARTVEE,
    SALON,
    SEARCH_SOURCES,
    TITLE,
    lead,
    looking_at_lead,
    named,
    naming,
    reading,
    saving_named,
    searching_web,
)

FROM_ARTVEE = (TITLE, "artvee.com", f"{ARTIST}, {TITLE}")
SEA = ("The Restless Sea", "art.salon", "The Restless Sea by Karl")
ONLY_SALON = "Match not confirmed: only art.salon gives this title."
SAME = as_file(brushwork(7).resize((640, 480)))


def problem(answer: object) -> str:
    assert isinstance(answer, dict), answer
    return str(answer.get("problem", ""))


@pytest.mark.usefixtures("artvee", "salon")
def test_a_confirmed_match_names_each_website_with_what_it_gave(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    script = Script(
        [
            SEARCH_SOURCES,
            searching_web(welle),
            reading("artvee.com", "art.salon"),
            looking_at_lead(welle, "artvee.com"),
            naming(
                "artvee.com",
                title=FROM_ARTVEE,
                artist=(ARTIST, "artvee.com", "karl  HAGEMEISTER, Die Welle"),
                year=("1910", "art.salon", "painted it about 1910"),
            ),
            saving_named(
                description="Waves roll to the shore. The sea is grey.",
            ),
        ]
    )
    scripts.append(script)
    assert curated(client, welle)["result"] == "curated"

    assert named(script)["confirmed"] is True
    assert "Waves roll" in named(script)["description"]
    found = details(client, welle)
    assert (found["title"], found["artist"], found["year"]) == (TITLE, ARTIST, 1910)
    assert found["match_not_confirmed"] is False
    origins = found["origins"]
    artvee = {"type": "source", "name": "artvee.com", "link": ARTVEE}
    assert (origins["title"], origins["artist"]) == (artvee, artvee)
    assert origins["year"] == {"type": "source", "name": "art.salon", "link": SALON}
    assert origins["description"] == {**artvee, "type": "curator"}
    assert (
        told(
            "facts-taken",
            taken=[
                {"facts": ["title", "artist"], "site": "artvee.com"},
                {"facts": ["year"], "site": "art.salon"},
            ],
        )
        in found["curator_steps"]
    )


@pytest.mark.usefixtures("artvee")
def test_a_caption_that_tavily_wrote_itself_proves_nothing(
    client: TestClient, scripts: list[Script], welle: str, tavily: Tavily
) -> None:
    tavily.pages[0]["images"][1]["description"] = "The Restless Sea, a stormy scene"
    sea = ("The Restless Sea", "artvee.com", "The Restless Sea")
    script = Script(
        [
            SEARCH_SOURCES,
            searching_web(welle),
            reading("artvee.com"),
            naming("artvee.com", title=sea),
        ]
    )
    scripts.append(script)
    curated(client, welle)
    assert "is not on that page" in problem(script.answers[-1])


UNREAD = "none that you read"


@pytest.mark.parametrize(
    ("facts", "why"),
    [
        ({"title": (TITLE, "art.salon", TITLE)}, UNREAD),
        ({"title": (TITLE, "artvee.com", "Die Welle (Bewegte Luft)")}, "not on that"),
        ({"title": (TITLE, "artvee.com", "Die Welle")}, "Not every word"),
        ({"title": (TITLE, "artvee.com", "Di")}, "3 to 300"),
        ({"title": (TITLE, "artvee.com", "x" * 301)}, "3 to 300"),
        ({"title": ("?!", "artvee.com", "Die Welle")}, "Not every word"),
        ({"artist": ("Max Liebermann", "artvee.com", ARTIST)}, "Not every word"),
        ({"year": ("1916", "artvee.com", "painted in 1915")}, "four digits"),
        ({"year": ("about", "artvee.com", "painted in 1915")}, "four digits"),
        ({"year": ("1915", "art.salon", "painted in 1915")}, UNREAD),
    ],
)
@pytest.mark.usefixtures("artvee", "salon")
def test_what_the_page_does_not_say_is_refused(
    client: TestClient,
    scripts: list[Script],
    welle: str,
    facts: dict[str, tuple[str, str, str]],
    why: str,
) -> None:
    """Only the page of artvee.com is read."""
    script = Script(
        [
            SEARCH_SOURCES,
            searching_web(welle),
            reading("artvee.com"),
            naming("artvee.com", **{"title": FROM_ARTVEE, **facts}),
            naming("artvee.com", title=FROM_ARTVEE),
        ]
    )
    scripts.append(script)
    curated(client, welle)
    assert why in problem(script.answers[3])
    # It can try again.
    assert script.answers[4]["confirmed"] is True


@pytest.mark.usefixtures("artvee")
def test_all_that_is_wrong_is_told_at_once(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    script = Script(
        [
            SEARCH_SOURCES,
            searching_web(welle),
            reading("artvee.com"),
            naming(
                "artvee.com",
                title=("The Wave", "artvee.com", "Die Welle"),
                year=("1916", "artvee.com", "painted in 1915"),
            ),
        ]
    )
    scripts.append(script)
    curated(client, welle)
    assert "word of the title" in problem(script.answers[3])
    assert "four digits" in problem(script.answers[3])


@pytest.mark.usefixtures("another_picture")
def test_without_seeing_pictures_only_a_recognized_one_counts(
    client: TestClient, scripts: list[Script], welle: str, model: ModelStore
) -> None:
    without_pictures(model)
    script = Script(
        [
            SEARCH_SOURCES,
            searching_web(welle),
            reading("art.salon"),
            naming("art.salon", title=SEA),
        ]
    )
    scripts.append(script)
    curated(client, welle)
    assert "cannot be a match" in problem(script.answers[3])


@pytest.mark.usefixtures("artvee")
def test_a_model_without_pictures_can_use_the_web(
    client: TestClient, scripts: list[Script], welle: str, model: ModelStore
) -> None:
    without_pictures(model)
    script = Script(
        [
            SEARCH_SOURCES,
            searching_web(welle),
            reading("artvee.com"),
            naming("artvee.com", title=("Die Welle", "artvee.com", TITLE)),
            saving_named(),
        ]
    )
    scripts.append(script)
    assert curated(client, welle)["result"] == "curated"
    assert details(client, welle)["origins"]["title"]["name"] == "artvee.com"


@pytest.mark.usefixtures("artvee")
def test_a_lead_itself_is_never_a_match(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    def save_lead(script: Script) -> Calls:
        given = {"verdict": "the same work", "result": lead(script, "artvee.com")}
        return [("save_details", {"notes": "Found.", **CHOSEN, **given})]

    script = Script([SEARCH_SOURCES, searching_web(welle), save_lead])
    scripts.append(script)
    curated(client, welle)
    assert "with name_web_work" in problem(script.answers[2])
    assert details(client, welle)["title"] == "Die Welle"


@pytest.mark.usefixtures("artvee")
def test_what_the_user_filled_in_stays(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    edit(client, welle, {"title": "Mine", "year": None})
    script = Script(
        [
            SEARCH_SOURCES,
            searching_web(welle),
            reading("artvee.com"),
            looking_at_lead(welle, "artvee.com"),
            naming(
                "artvee.com",
                title=FROM_ARTVEE,
                artist=(ARTIST, "artvee.com", ARTIST),
            ),
            saving_named(),
        ]
    )
    scripts.append(script)
    curated(client, welle)
    found = details(client, welle)
    assert (found["title"], found["artist"]) == ("Mine", ARTIST)


@pytest.mark.usefixtures("artvee")
def test_an_artist_and_year_can_have_the_page_and_words_of_the_title(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    def name(script: Script) -> Calls:
        page = lead(script, "artvee.com")
        given = {
            "title": TITLE,
            "title_page": page,
            "title_quote": f"{ARTIST}, {TITLE}",
            "artist": ARTIST,
        }
        return [("name_web_work", {"picture": page, **given})]

    script = Script([SEARCH_SOURCES, searching_web(welle), reading("artvee.com"), name])
    scripts.append(script)

    curated(client, welle)

    assert (named(script)["title"], named(script)["artist"]) == (TITLE, ARTIST)


@pytest.mark.usefixtures("artvee")
def test_a_program_can_name_a_work(
    client: TestClient, scripts: list[Script], welle: str, model: ModelStore
) -> None:
    """None of its inputs is of a class that a program does not have."""
    lines = tuple(
        Line(one, passed=True) for one in ("answers", "tools", "pictures", "steps")
    )
    model.change(lambda one: replace(one, test=TrialResult(lines)))
    program = (
        f"await search_sources(words='{ARTIST}')\n"
        f"found = await search_web(words='{ARTIST} Die Welle')\n"
        "page = [one for one in found['leads'] if one['site'] == 'artvee.com'][0]\n"
        "page = page['reference']\n"
        "read = await read_web_page(reference=page)\n"
        f"await name_web_work(picture=page, title='{TITLE}', title_page=page,"
        f" title_quote='{TITLE}', year=1915, year_page=page,"
        " year_quote='painted in 1915')"
    )
    script = Script([program])
    scripts.append(script)

    curated(client, welle)

    assert script.retries == []
    assert named(script)["confirmed"] is True
    assert named(script)["year"] == 1915
