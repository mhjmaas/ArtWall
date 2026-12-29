"""The task that proposes the lists: its goal, its tools, and its limits."""

from __future__ import annotations

from pydantic_ai import Tool

from artwall.catalog.lists.proposing.suggested_before import SuggestedBefore
from artwall.curator.lists.tool import Accepted, propose_lists_tool
from artwall.curator.suggested_before import told_before
from artwall.curator.task import Task, TaskLimits
from artwall.curator.tools.answers import reported
from artwall.curator.writing import ABOUT_LISTS, told_about
from artwall.languages.offered import ENGLISH

GOAL = (
    "Propose the complete lists of styles, tags, and collections that suit this"
    " collection of art, for the user to look through. First look through the art"
    " folders, and look into folders that together hold most of the art: with many"
    " folders a few works in each, with one or two folders many works in them. Read"
    " file names and details, and look at pictures when you can. Read the lists"
    " that the user has now: keep the starter entries that fit the art, leave out"
    " those that do not, and add your own from folder names, file names, pictures,"
    " and anything else the tools tell. When folders and files say little, rely"
    " more on the starter lists. Folder names are hints, not facts. A style is the"
    " one art style of a work; anything more is a tag, such as a subject, a season,"
    " a time of day, or a technique. A collection is a theme across folders, such"
    " as “Harbours and boats”, never one folder over again. Propose at most 60"
    " styles, 120 tags, and 30 collections. Give each a name, a sentence about what"
    " belongs in it as you would say it to a person, and a short reason, such as"
    " “From the folder By Style/Impressionism, 1,240 works”. Then propose the"
    " complete lists with propose_lists. It tells you when you have not looked at"
    " enough of the art yet."
)

# Larger than for one artwork, because it studies all of the art.
LIMITS = TaskLimits(requests=200, seconds=30 * 60)


def proposing_task(
    accepted: Accepted,
    limits: TaskLimits = LIMITS,
    language: str = ENGLISH,
    before: SuggestedBefore | None = None,
) -> Task:
    """Return the task, whose tool keeps the proposal that it accepts in accepted. The
    Curator writes in the language, and hears what it suggested before, if anything."""
    told = told_before(before) if before else []
    return Task(
        name="Proposing the lists",
        goal=f"{GOAL}\n\n{told_about(ABOUT_LISTS, language)}",
        request="\n\n".join(["Study the art, and propose the lists.", *told]),
        tools=(
            "look_through_art_folders",
            "find_art",
            "read_artwork",
            "look_at_picture",
            "read_lists",
        ),
        extra=(Tool(reported(propose_lists_tool(accepted))),),
        limits=limits,
        language=language,
        forget=accepted.forget,
    )
