"""Asking the Curator again before a work is saved: for a style and tags when it would
end up without them, about a picture that Artwall recognized, and which artist of the
user's art a match is by.

What a work ends up with is what saving would make of it, by the rules of the catalog.
Each is asked for once per work of a task, and all that is known at once, so that a task
always comes to its end. Which artist it is, is asked once for each name of a work.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from artwall.artworks.origins import FILE
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import name_key
from artwall.catalog.choices import Choices
from artwall.catalog.curation import Curation, SwitchedOff, apply_curation, why_it_stays
from artwall.catalog.lists.store import Lists
from artwall.curator.curating.artist_names import WhichArtist
from artwall.curator.curating.choosing import may_use
from artwall.curator.curating.matching.overruled import about_overruled
from artwall.lookup.recent_results import FoundResult

NO_STYLE = (
    "This work would have no style. Save the details again with everything else the"
    " same, and with the closest style in the lists as style."
)
NO_STYLE_EITHER = (
    " The work would also have no style. Give the closest style in the lists as style"
    " when you save again."
)
HOW_TO_CHOOSE = (
    " A new style that you suggest only waits for the user, so choose the closest one as"
    " well. Only when not even that one fits, say why in why_no_style."
)
TAGS_AS_WELL = " Choose the tags that fit as well."
NO_TAGS = (
    "This work has no tags that say something about it, and nearly every work has at"
    " least one that fits: the subject, the place, the season or time of day, or the"
    " technique. Save the details again with everything else the same, and with the tags"
    " in the lists that fit, but none that the user removed. If none fits, leave it at"
    " this."
)

WEB_FIRST = (
    "You did not search the web yet, and it may have this work. Search it with"
    " search_web, with the ID of the work as like, before you say “no clear match”. When"
    " that finds nothing either, save the details again with everything else the same."
)


@dataclass(frozen=True)
class Missing:
    """What a work would end up without, although the Curator was to look at it."""

    style: bool
    tags: bool


def missing_after(
    record: ArtworkRecord,
    curation: Curation,
    choices: Choices,
    lists: Lists,
    switched_off: SwitchedOff,
) -> Missing:
    """Return what the work would miss after saving, given as it is stored now."""
    after = apply_curation(record, curation, choices, switched_off=switched_off)
    # A tag from the file says nothing about the picture, unless the Curator chose it.
    chosen = {name_key(name) for name in curation.tags}
    says_something = any(
        name_key(name) in chosen or after.origins.tags.get(name, FILE) != FILE
        for name in after.tags
    )
    removed = {name_key(name) for name in record.removed_tags}
    return Missing(
        style=not after.style
        and why_it_stays(record, "style", choices, curation.status) is None,
        tags="tags" in choices.parts
        and not says_something
        and not may_use(lists, "tag").keys() <= removed,
    )


@dataclass
class Questions:
    """What the Curator was asked, by the works of a task that it was about."""

    style: set[str] = field(default_factory=set)
    tags: set[str] = field(default_factory=set)
    overruled: set[str] = field(default_factory=set)
    better_match: set[str] = field(default_factory=set)
    web: set[str] = field(default_factory=set)
    # With the name, because a second match can be by somebody else.
    artists: set[tuple[str, str]] = field(default_factory=set)

    def ask_before_saving(
        self,
        artwork_id: str,
        missing: Missing,
        lists: Lists,
        overruled: Sequence[FoundResult],
        *,
        gives_up: bool,
        sees_pictures: bool,
        artist: WhichArtist,
        web_is_left: bool = False,
    ) -> dict[str, object]:
        """Return what to ask before a work is saved, and note that it was asked: about
        the results in which Artwall recognized it, although the Curator found no match
        or gave one that no picture confirmed, to search the web when that is left,
        which artist it is, and for a style. Nothing when none of that is new, or when
        there are no styles to choose from."""
        told: dict[str, object] = {}
        problem = ""
        # A model can give another result first, and then give the work up.
        asked = self.overruled if gives_up else self.better_match
        if overruled and artwork_id not in asked:
            asked.add(artwork_id)
            told = about_overruled(
                overruled, gives_up=gives_up, sees_pictures=sees_pictures
            )
            problem = str(told["problem"])
        elif web_is_left and not overruled and artwork_id not in self.web:
            self.web.add(artwork_id)
            problem = WEB_FIRST
        named = (artwork_id, name_key(artist.name))
        if artist.is_open and named not in self.artists:
            self.artists.add(named)
            question = artist.question()
            told |= question
            problem = f"{problem} {question['problem']}".strip()
        if missing.style and artwork_id not in self.style and may_use(lists, "style"):
            self.style.add(artwork_id)
            problem += (NO_STYLE_EITHER if problem else NO_STYLE) + HOW_TO_CHOOSE
        if not problem:
            return {}
        return {**told, "problem": problem + (TAGS_AS_WELL if missing.tags else "")}

    def ask_for_tags(self, artwork_id: str, missing: Missing) -> dict[str, str]:
        """Return what to ask about a work that was saved without tags, and note that
        it was asked. Nothing when the work has some, or when it was asked before."""
        if not missing.tags or artwork_id in self.tags:
            return {}
        self.tags.add(artwork_id)
        return {"tags_missing": NO_TAGS}
