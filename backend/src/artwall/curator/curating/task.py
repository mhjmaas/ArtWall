"""The task that curates artwork: its goal, its tools, and its limits."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic_ai import Tool

from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import name_key
from artwall.catalog.choices import EVERYTHING, PARTS, Choices, Part
from artwall.curator.curating.tool import Saved, save_details_tool
from artwall.curator.task import Task, TaskLimits, ToolName
from artwall.curator.tools.answers import reported

# Artwall keeps these whatever the Curator saves, so its notes must not tell otherwise.
NAMES_STAY = (
    " You can add tags and collections, but never take off those from the file or the"
    " user, so do not write that you did."
)
DESCRIPTION_STAYS = (
    " A description from the file or the user always stays, as the origins of the work"
    " tell, and so does one that the user cleared. When only what is missing is filled"
    " in, any description stays. Such a work needs no description: do not look for"
    " another, and save the details without one."
)
GOAL = (
    "Fill in the details of works of art in the user's collection, with facts from"
    " the user's metadata sources. Read each work: its file name and folder often"
    " hold the artist and the title, in many forms. They are often wrong or"
    " incomplete, and correcting them is part of your work. A different title is"
    " never by itself a reason to dismiss a result: the pictures decide. A title that"
    " only says more than the file's is often the full title of the same work."
    " Look at its picture when you can. Search the sources with the words that most"
    " likely find it, with the ID of the work as like, and compare"
    " the pictures of the results with the user's picture. A result with"
    " same_picture shows the same work, because Artwall recognized it; a closeness"
    " alone never tells. The year does not decide"
    " a match, because files rarely have it. Say “the same work” only when a result"
    " is clearly the same work, and give its reference; otherwise say “no clear"
    " match”, with the results you considered and why none is the same. Never give"
    " a title, artist, year, or link of your own: they come only from the result."
    " When searching finds no clear match and you know the artist, use"
    " list_artist_works with the artist, and with the ID of the"
    " work as like, to get the artist's works whose pictures are closest to it. Look"
    " at the user's picture and at the closest ones before you say “the same work”."
    " As soon as you have seen that a result is clearly the same work, stop searching"
    " and comparing, and save it."
    " When you have no tool to look at pictures, let Artwall compare them for you: a"
    " result by the same artist with same_picture is the same work, also when its"
    " title differs. When none has same_picture and none has the same title, say “no"
    " clear match”, with the closest among the results you considered."
    " Then save the details of each work with save_details, and write short notes"
    " for the user in plain words: what you found, and why."
    + DESCRIPTION_STAYS
    + NAMES_STAY
)
# With WikiArt switched on.
WIKIART_GOAL = (
    " When no result of search_sources is the same work, search WikiArt as well, with"
    " search_wikiart, before you say “no clear match”. When list_artist_works has no"
    " match either, use list_artist_works_in_wikiart in the same way."
)
# With Wikipedia switched on.
WIKIPEDIA_GOAL = (
    " Wikipedia is there mainly for more accurate descriptions. Once you know which"
    " result is the same work, and the work still needs a description, read about it"
    " with read_wikipedia and the reference of that result before you save. Then"
    " rewrite the description in English from what it says about the work, with the"
    " reference of the article as description_from. When Wikipedia tells nothing more,"
    " use the description of the result, or leave it out when that says little. Never"
    " add facts of your own. Only as a last resort, when no other source has the same"
    " work, search Wikipedia with search_wikipedia before you say “no clear match”."
    " Compare the pictures of what it finds as you do for the other sources."
)
# With WikiArt switched on, after what is said about Wikipedia.
WIKIART_DESCRIPTION_GOAL = (
    " WikiArt can also have a description of a work that another source found. When you"
    " know which result is the same work, the work still needs a description, and"
    " nothing you read so far tells enough to write one, use read_wikiart with the"
    " reference of that result before you leave the description out. Then rewrite the"
    " description in English from its text, with the reference it gives as"
    " description_from. The match stays the result that you found first."
)
# Without the details, it chooses from the lists only.
LISTS_GOAL = (
    "Choose the style, tags, or collections of works of art in the user's"
    " collection, only from the user's lists. Read each work: its file name, folder,"
    " and details. Look at its picture when you can. Do not look the works up: their"
    " title, artist, year, and description stay as they are. Then save what you"
    " chose for each work with save_details, with the verdict “no clear match”, and"
    " write short notes for the user in plain words: what you chose, and why."
    + NAMES_STAY
)
PART_WORDS: dict[Part, str] = {
    "details": "details from the sources (title, artist, year, and description)",
    "style": "style",
    "tags": "tags",
    "collections": "collections",
}
LIMITS = TaskLimits()

# One work of art per task, or a few by the same artist together. The test with a
# real model (#57) tells which works best. The queue takes one work per task while
# this is "one"; "by-artist" would need it to take the works of an artist together.
Together = Literal["one", "by-artist"]
TOGETHER: Together = "one"
# At most this many works by the same artist in one task.
MOST_TOGETHER = 4


def grouped(
    records: Sequence[ArtworkRecord], together: Together = TOGETHER
) -> list[tuple[str, ...]]:
    """Return the Artwork IDs of each task, in the order of their first work.

    Works without an artist go alone, because nothing tells that they belong
    together.
    """
    if together == "one":
        return [(record.id,) for record in records]
    groups: list[list[str]] = []
    filling: dict[str, list[str]] = {}
    for record in records:
        key = name_key(record.artist or "")
        group = filling.get(key) if key else None
        if group is None or len(group) == MOST_TOGETHER:
            group = []
            groups.append(group)
            if key:
                filling[key] = group
        group.append(record.id)
    return [tuple(group) for group in groups]


def _asked(choices: Choices) -> str:
    """Tell what the user chose to look at, and how."""
    parts = [PART_WORDS[part] for part in PARTS if part in choices.parts]
    named = parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} and {parts[-1]}"
    again = [PART_WORDS[part] for part in PARTS if part in choices.again]
    if not again:
        how = "Only fill in what is missing: what the work has stays."
    elif len(again) == len(parts):
        how = "Choose them all again, but keep a value when nothing better is found."
    else:
        how = (
            f"Choose its {' and '.join(again)} all again; for the rest, only fill in"
            " what is missing."
        )
    return f"Look only at its {named}. {how}"


# The tools of every task that curates, and those that look the details up.
TOOLS: tuple[ToolName, ...] = (
    "read_artwork",
    "look_at_picture",
    "find_art",
    "read_lists",
)
SOURCE_TOOLS: tuple[ToolName, ...] = (
    "search_sources",
    "list_artist_works",
    "look_at_found_picture",
)
WIKIART_TOOLS: tuple[ToolName, ...] = (
    "search_wikiart",
    "read_wikiart",
    "list_artist_works_in_wikiart",
)
WIKIPEDIA_TOOLS: tuple[ToolName, ...] = ("read_wikipedia", "search_wikipedia")


def curating_task(
    artwork_ids: tuple[str, ...],
    saved: Saved,
    choices: Choices = EVERYTHING,
    limits: TaskLimits = LIMITS,
    *,
    wikiart: bool = False,
    wikipedia: bool = False,
) -> Task:
    """Return the task for one work of art, or a few by the same artist, that looks
    at what the user chose, in WikiArt and Wikipedia too when they are on. Its tool
    keeps what it accepts in saved, until the task is done."""
    many = len(artwork_ids) > 1
    listed = ", ".join(f"“{artwork_id}”" for artwork_id in artwork_ids)
    request = (
        f"Curate the works of art with the IDs {listed}, by the same artist."
        if many
        else f"Curate the work of art with the ID {listed}."
    )
    details = "details" in choices.parts
    goal = GOAL if details else LISTS_GOAL
    own: tuple[ToolName, ...] = ()
    if details and wikiart:
        goal += WIKIART_GOAL
        own += WIKIART_TOOLS
    if details and wikipedia:
        goal += WIKIPEDIA_GOAL
        own += WIKIPEDIA_TOOLS
    if details and wikiart:
        goal += WIKIART_DESCRIPTION_GOAL
    return Task(
        name="Curating",
        goal=goal,
        request=request if choices == EVERYTHING else f"{request} {_asked(choices)}",
        tools=TOOLS + (SOURCE_TOOLS if details else ()) + own,
        extra=(Tool(reported(save_details_tool(artwork_ids, saved, choices))),),
        limits=limits,
        artwork_ids=artwork_ids,
    )
