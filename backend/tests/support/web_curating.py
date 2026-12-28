"""Turns of a scripted model that searches the web, reads pages, and says what a work
is."""

from __future__ import annotations

from typing import Any

from support.curating import CHOSEN
from support.scripted_model import Calls, Script, Turn

SEARCH_SOURCES: Turn = [("search_sources", {"words": "Hagemeister Welle"})]
FILE = "Die Welle.jpg"
"""The work in the art root that no source has."""
TITLE = "Die Welle (Bewegte See)"
"""What the web calls it."""
ARTIST = "Karl Hagemeister"
ARTVEE = "https://artvee.com/dl/die-welle/"
ARTVEE_PICTURE = "https://mdl.artvee.com/die-welle.jpg"
SALON = "https://www.art.salon/hagemeister"
SALON_PICTURE = "https://art.salon/pictures/sea.jpg"


def searching_web(artwork: str | None, words: str = "Hagemeister Die Welle") -> Turn:
    """A turn that searches the web, for pictures like the work if one is given."""
    like = {"like": artwork} if artwork else {}
    return [("search_web", {"words": words, **like})]


def leads(script: Script) -> list[dict[str, Any]]:
    """Return every lead that the task got."""
    return [
        lead
        for answer in script.answers
        if isinstance(answer, dict)
        for lead in answer.get("leads", [])
    ]


def lead(script: Script, site: str) -> str:
    """Return the reference of the latest lead of a website."""
    return str([one for one in leads(script) if one["site"] == site][-1]["reference"])


def reading(*sites: str) -> Turn:
    """A turn that reads the pages of websites."""

    def calls(script: Script) -> Calls:
        return [("read_web_page", {"reference": lead(script, site)}) for site in sites]

    return calls


def looking_at_lead(artwork: str, site: str) -> Turn:
    """A turn that looks at the user's picture and that of a lead."""

    def calls(script: Script) -> Calls:
        return [
            ("look_at_picture", {"of": artwork}),
            ("look_at_picture", {"of": lead(script, site)}),
        ]

    return calls


def naming(
    picture: str, *, title_language: str = "", **facts: tuple[str, str, str]
) -> Turn:
    """A turn that says what the work in the picture of a website is. Each fact is a
    value, the website whose page says so, and the words there."""

    def calls(script: Script) -> Calls:
        given = {"title_language": title_language} if title_language else {}
        for name, (value, site, quote) in facts.items():
            page = lead(script, site)
            given |= {name: value, f"{name}_page": page, f"{name}_quote": quote}
        return [("name_web_work", {"picture": lead(script, picture), **given})]

    return calls


def named(script: Script) -> dict[str, Any]:
    """Return what the latest naming of a work gave."""
    answers = [one for one in script.answers if isinstance(one, dict)]
    found: dict[str, Any] = [one for one in answers if "confirmed" in one][-1]
    return found


def saving_named(**more: Any) -> Turn:
    """A turn that saves the work as it was named."""

    def calls(script: Script) -> Calls:
        given = {
            "verdict": "the same work",
            "result": named(script)["reference"],
            "notes": "Found on the web.",
            **CHOSEN,
            **more,
        }
        if given.get("description"):
            given["description_from"] = given["result"]
        return [("save_details", given)]

    return calls
