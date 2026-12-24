"""What confirms the title of a work from the web, once Artwall recognized it."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.client import rescan
from support.curating import curated, details
from support.curator_runs import artwork_id
from support.fake_tavily import Tavily, tavily_page
from support.fake_websites import Websites, html, leading_to
from support.paintings import as_file, brushwork
from support.scripted_model import Calls, Script, Turn
from support.web_curating import (
    ARTIST,
    FILE,
    SEARCH_SOURCES,
    TITLE,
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


def told(answer: dict[str, Any]) -> tuple[bool, str | None]:
    return answer["confirmed"], answer.get("description")


@pytest.mark.usefixtures("salon")
def test_a_title_that_only_one_website_gives_is_not_confirmed(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    script = Script(
        [
            SEARCH_SOURCES,
            searching_web(welle),
            reading("art.salon"),
            looking_at_lead(welle, "art.salon"),
            naming("art.salon", title=SEA),
            saving_named(),
        ]
    )
    scripts.append(script)
    curated(client, welle)

    assert told(named(script)) == (False, None)
    assert "Another website" in named(script)["next"]
    found = details(client, welle)
    assert (found["title"], found["match_not_confirmed"]) == ("The Restless Sea", True)
    assert found["curators_notes"].endswith(f"Found on the web. {ONLY_SALON}")


@pytest.mark.usefixtures("salon")
def test_curating_again_does_not_confirm_a_title_by_itself(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    """The work has the title from the web by now, and not from its file."""
    turns: list[Turn] = [
        SEARCH_SOURCES,
        searching_web(welle),
        reading("art.salon"),
        looking_at_lead(welle, "art.salon"),
        naming("art.salon", title=SEA),
        saving_named(),
    ]
    for _ in range(2):
        scripts.append(Script(list(turns)))
        curated(client, welle)
        assert details(client, welle)["match_not_confirmed"] is True


@pytest.mark.usefixtures("salon")
def test_the_title_of_the_file_confirms_it(
    client: TestClient, scripts: list[Script], welle: str, tavily: Tavily
) -> None:
    tavily.pages[0]["raw_content"] = "Die Welle, by Karl Hagemeister"
    script = Script(
        [
            SEARCH_SOURCES,
            searching_web(welle),
            reading("art.salon"),
            naming("art.salon", title=("Die Welle", "art.salon", "DIE WELLE")),
        ]
    )
    scripts.append(script)
    curated(client, welle)
    assert named(script)["confirmed"] is True


@pytest.mark.parametrize(
    ("site", "number", "confirmed"),
    [
        ("gallery.example", 7, True),
        ("gallery.example", 3, False),
        ("shop.art.salon", 7, False),
    ],
    ids=["another website", "another picture there", "the same website"],
)
@pytest.mark.usefixtures("salon")
def test_another_website_that_shows_the_work_confirms_the_title(
    client: TestClient,
    scripts: list[Script],
    welle: str,
    tavily: Tavily,
    websites: Websites,
    site: str,
    number: int,
    confirmed: bool,
) -> None:
    picture = f"https://{site}/1.jpg"
    websites.add_picture(picture, as_file(brushwork(number)))
    text = "“the RESTLESS sea” – a print"
    tavily.pages.append(tavily_page(f"https://{site}/", "Prints", text, (picture, "")))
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
    assert named(script)["confirmed"] is confirmed


def test_a_page_that_shows_other_works_proves_only_the_caption(
    client: TestClient,
    scripts: list[Script],
    welle: str,
    tavily: Tavily,
    websites: Websites,
) -> None:
    """The page is about one work, and shows the user's further down with a caption of
    its own. Artwall reads it itself, because Tavily gives no text."""
    page = "https://blog.example/orchard"
    websites.add_picture("https://blog.example/own.jpg", SAME)
    websites.add_picture("https://blog.example/o.jpg", as_file(brushwork(3)))
    websites.sites[page] = html(
        "<h1>Orchard at La Louvière</h1><img src=o.jpg alt='Orchard at La Louvière'>"
        "<figure><img src=own.jpg><figcaption>Amberleyn jokilaakso (Arunjoki)"
        "</figcaption></figure>",
        "Orchard at La Louvière",
    )
    tavily.pages = [tavily_page(page, "Orchard at La Louvière", None)]
    orchard = ("Orchard at La Louvière", "blog.example", "Orchard at la Louviere")
    amberley = ("Amberleyn jokilaakso", "blog.example", "Amberleyn jokilaakso")
    script = Script(
        [
            SEARCH_SOURCES,
            searching_web(welle),
            reading("blog.example"),
            naming("blog.example", title=orchard),
            naming("blog.example", title=amberley),
        ]
    )
    scripts.append(script)
    curated(client, welle)

    pictures = script.answers[2]["pictures"]
    assert pictures[0] == {
        "caption": "Amberleyn jokilaakso (Arunjoki)",
        "is_the_users_work": True,
    }
    # Both are on the page, but only one is what it says about the user's work.
    about_the_page, about_the_picture = script.answers[-2:]
    assert (about_the_page["confirmed"], about_the_page.get("description")) == (
        False,
        None,
    )
    assert about_the_picture["confirmed"] is True


@pytest.mark.usefixtures("another_picture")
def test_a_picture_that_only_the_curator_finds_the_same_is_not_confirmed(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    script = Script(
        [
            SEARCH_SOURCES,
            searching_web(welle),
            reading("art.salon"),
            naming("art.salon", title=SEA),
            looking_at_lead(welle, "art.salon"),
            naming("art.salon", title=SEA),
            saving_named(),
        ]
    )
    scripts.append(script)
    curated(client, welle)

    assert "Look at both pictures" in problem(script.answers[3])
    assert told(named(script)) == (False, None)
    found = details(client, welle)
    assert found["match_not_confirmed"] is True
    assert found["curators_notes"].endswith(
        "Match not confirmed: Artwall did not recognize your work in the picture from"
        " art.salon. The Curator looked at both pictures and found it the same."
    )


def test_an_old_address_that_leads_to_the_same_page_is_no_other_website(
    client: TestClient,
    scripts: list[Script],
    welle: str,
    tavily: Tavily,
    websites: Websites,
) -> None:
    old, new = "https://old-salon.example/", "https://salon.example/"
    websites.add_picture("https://salon.example/1.jpg", SAME)
    websites.sites[old] = leading_to(new)
    websites.sites[new] = html("<img src=1.jpg>The Restless Sea", "Prints")
    picture = ("https://salon.example/1.jpg", "")
    tavily.pages = [
        tavily_page(one, "The Restless Sea", None, picture) for one in (old, new)
    ]
    sea = ("The Restless Sea", "salon.example", "The Restless Sea")
    script = Script(
        [
            SEARCH_SOURCES,
            searching_web(welle),
            reading("old-salon.example", "salon.example"),
            naming("salon.example", title=sea),
        ]
    )
    scripts.append(script)
    curated(client, welle)
    assert named(script)["confirmed"] is False


@pytest.mark.usefixtures("salon")
def test_a_picture_that_is_recognized_later_proves_no_title(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    script = Script(
        [
            SEARCH_SOURCES,
            searching_web(None),
            reading("art.salon"),
            looking_at_lead(welle, "art.salon"),
            naming("art.salon", title=SEA),
            searching_web(welle),
            saving_named(),
        ]
    )
    scripts.append(script)
    curated(client, welle)
    found = details(client, welle)
    assert found["match_not_confirmed"] is True
    assert found["curators_notes"].endswith(ONLY_SALON)


@pytest.mark.usefixtures("salon")
def test_what_is_found_after_naming_can_still_confirm_the_title(
    client: TestClient,
    scripts: list[Script],
    welle: str,
    tavily: Tavily,
    websites: Websites,
) -> None:
    picture = "https://gallery.example/1.jpg"
    websites.add_picture(picture, SAME)

    def another_search(script: Script) -> Calls:
        page = "https://gallery.example/"
        tavily.pages.append(tavily_page(page, "The restless sea", "", (picture, "")))
        return [("search_web", {"words": "The Restless Sea", "like": welle})]

    script = Script(
        [
            SEARCH_SOURCES,
            searching_web(welle),
            reading("art.salon"),
            looking_at_lead(welle, "art.salon"),
            naming("art.salon", title=SEA),
            another_search,
            saving_named(),
        ]
    )
    scripts.append(script)
    curated(client, welle)
    assert named(script)["confirmed"] is False
    assert details(client, welle)["match_not_confirmed"] is False


@pytest.mark.usefixtures("artvee")
def test_a_recognized_picture_counts_after_a_scan_gave_the_work_another_id(
    client: TestClient, scripts: list[Script], welle: str, art_root: Path
) -> None:
    """As when its file changes while it waits in the queue."""
    brushwork(7).resize((800, 600)).save(art_root / "Seascapes" / FILE)
    rescan(client)
    now = artwork_id(client, FILE)
    assert now != welle
    script = Script(
        [
            SEARCH_SOURCES,
            searching_web(None),
            reading("artvee.com"),
            naming("artvee.com", title=(TITLE, "artvee.com", f"{ARTIST}, {TITLE}")),
            looking_at_lead(now, "artvee.com"),
            saving_named(),
        ]
    )
    scripts.append(script)

    assert curated(client, welle)["result"] == "curated"

    assert named(script)["confirmed"] is True
    assert details(client, now)["match_not_confirmed"] is False
