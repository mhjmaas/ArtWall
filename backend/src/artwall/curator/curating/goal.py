"""What the Curator is to reach when it curates, by what the user chose and which
sources are on.

It reads as a briefing, in the order of the work. What a tool enforces, or what
advice.py says at the right moment, is not in it.
"""

from __future__ import annotations

from artwall.catalog.saving.choices import Choices, Part
from artwall.curator.curating.choosing import LIST_OF
from artwall.curator.curating.texts import listed
from artwall.curator.writing import ABOUT_A_WORK, called, told_about

LOOK_UP = "Fill in the details of one work of art in the user's collection."
CHOOSE = (
    "Choose the {parts} of one work of art in the user's collection. Do not look the"
    " work up: its other details stay as they are. Save it with the verdict “no clear"
    " match”."
)
NOTHING_TO_CHOOSE = (
    "The user asked for the {parts} of one work of art in their collection, but their"
    " lists have no entries for them that you may use. Do not look the work up. Suggest"
    " a new entry if one would suit it. Save it with the verdict “no clear match”, and"
    " tell in the notes that there was nothing to choose from."
)
EVIDENCE = (
    "The request ends with what Artwall found out about the work already.{sources}"
    " “may_change” names what you can change. All else stays as it is, whatever you"
    " save."
)
FROM_THE_SOURCES = " That includes what the user's sources have."
SAME_WORK = (
    "First decide which result is the same work. The pictures tell, so look at those of"
    " the closest results if you can. The title and the artist of the user's file are"
    " often wrong or incomplete, and correcting them is part of your work. So another"
    " title or year does not make it another work, and a longer title is often the full"
    " one. The file is often a crop for a wide screen, so another format or missing"
    " edges do not make it another work either. A result under another artist's name"
    " can be the same work, such as under its engraver, or a copy.\n\n"
    "With same_picture, Artwall recognized the work in the picture of a result. A"
    " closeness alone tells nothing. If you cannot see pictures, a result is the same"
    " work when it has the same artist and same_picture, or else the same artist and"
    " title. When several results are the same work, prefer one with same_picture."
)
SEARCH_ON = (
    "When no result is the same work, search on. Use search_sources with other words"
    " than Artwall did, if those are more likely to find it, such as its title in"
    " another language. Use list_artist_works when"
    " you know the artist and Artwall did not compare all of the works.{elsewhere}{web}"
    " Stop as soon as a result is clearly the same work. When none is, say “no clear"
    " match”, and give the closest ones as considered."
)
ELSEWHERE = " Then do the same in each other place that they offer as where."
WEB = (
    " When the sources have nothing, use search_web, first for the artist and the"
    " title. The title of a web page is often not that of the work, so read the pages"
    " and say what the work is with name_web_work."
)
DESCRIBE = (
    "Artwall takes the title, artist, year, and link from the result that you save."
    " When you may change the description, write it in {language} from a text about that"
    " result: one in “to_describe_it”, or else one that find_description finds. Never"
    " add facts of your own. Without a text, leave the description out."
)
CALL = (
    "The work also needs its title in {language}. Always tell as title_language which"
    " language the title of the result that you save is in, or without a match the"
    " title in the user's file. When that is not {language}, give title as well, as the"
    " label in a museum would have it in {language}: a title that a source or the file"
    " has, the original one, or a translation. Artwall prefers a title in {language}"
    " from the sources. Without a match, also give artist_name, if the work has an"
    " artist. Leave the title out when the work only has the name of a file, such as"
    " “IMG 2041”."
)
FROM_THE_LISTS = (
    "Choose the {parts} from the lists in the request, by what belongs in each entry."
    " This is your own judgment{always}. Go by the picture first, then by the artist"
    " and the year. If you cannot see pictures, choose only what the details support."
    " When the lists lack an entry that would suit the work, suggest it as well."
)
ALSO_WITHOUT_A_MATCH = ", also without a match"
STYLE = (
    "- Style: the one that suits the work best. The closest one is better than none."
    " The name of a folder is only a hint."
)
STYLE_OF_THE_RESULT = (
    " When the result that is the same work names a style, choose the one that it"
    " belongs to, also when the lists call it something else."
)
TAGS = (
    "- Tags: what you see of the subject, the place, the season or time of day, and the"
    " technique. Nearly every work has at least one that fits."
)
COLLECTIONS = "- Collections: every one that the work belongs in, if any."
NAMES_STAY = "The {names} that the file or the user gave the work always stay."
SAVE = (
    "Then save with save_details. Its notes are for the user: tell in a few plain"
    " sentences what you {did}, and why."
)


def goal_of(
    choices: Choices, asked: Choices, language: str, *, elsewhere: bool, web: bool
) -> str:
    """Return the goal of a task for what the user chose, given also without the parts
    for which there is nothing to choose. The language is the one to write in. Elsewhere
    tells whether WikiArt or Wikipedia is on, and web whether the web can be
    searched."""
    chosen = [part for part in LIST_OF if part in asked.parts]
    if "details" in asked.parts:
        paragraphs = [
            LOOK_UP,
            EVIDENCE.format(sources=FROM_THE_SOURCES),
            SAME_WORK,
            SEARCH_ON.format(
                elsewhere=ELSEWHERE if elsewhere else "", web=WEB if web else ""
            ),
            DESCRIBE.format(language=called(language)),
            CALL.format(language=called(language)),
        ]
    else:
        # Without any part, it tells for which ones there is nothing to choose.
        parts = listed(chosen or [part for part in LIST_OF if part in choices.parts])
        task = CHOOSE if chosen else NOTHING_TO_CHOOSE
        paragraphs = [task.format(parts=parts), EVIDENCE.format(sources="")]
    if chosen:
        paragraphs.append(_choosing(asked, chosen))
    did = "found" if "details" in asked.parts else "chose"
    paragraphs += [SAVE.format(did=did), told_about(ABOUT_A_WORK, language)]
    return "\n\n".join(paragraphs)


def _choosing(asked: Choices, chosen: list[Part]) -> str:
    """Return how to choose the parts that come from the lists."""
    looks_up = "details" in asked.parts
    always = ALSO_WITHOUT_A_MATCH if looks_up else ""
    lines = [FROM_THE_LISTS.format(parts=listed(chosen), always=always)]
    if "style" in chosen:
        lines.append(STYLE + (STYLE_OF_THE_RESULT if looks_up else ""))
    if "tags" in chosen:
        lines.append(TAGS)
    if "collections" in chosen:
        lines.append(COLLECTIONS)
    names = [part for part in chosen if part != "style"]
    if names:
        lines.append(NAMES_STAY.format(names=listed(names)))
    return "\n".join(lines)
