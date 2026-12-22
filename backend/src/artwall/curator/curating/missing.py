"""Asking the Curator for a style and tags when a work would end up without them.

What a work ends up with is what saving would make of it, by the rules of the catalog.
Each is asked for once per work of a task, so that a task always comes to its end.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from artwall.artworks.origins import FILE
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import name_key
from artwall.catalog.choices import Choices
from artwall.catalog.curation import Curation, SwitchedOff, apply_curation, why_it_stays
from artwall.catalog.lists.store import Lists
from artwall.curator.curating.choosing import may_use

NO_STYLE = (
    "This work would have no style. Save the details again with everything else the"
    " same, and with the closest style in the lists as style. A new style that you"
    " suggest only waits for the user, so choose the closest one as well. Only when"
    " not even that one fits, say why in why_no_style."
)
TAGS_AS_WELL = " Choose the tags that fit as well."
NO_TAGS = (
    "This work has no tags that say something about it, and nearly every work has at"
    " least one that fits: the subject, the place, the season or time of day, or the"
    " technique. Save the details again with everything else the same, and with the tags"
    " in the lists that fit, but none that the user removed. If none fits, leave it at"
    " this."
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
class Asked:
    """The works of a task that the Curator was asked to give a style or tags."""

    style: set[str] = field(default_factory=set)
    tags: set[str] = field(default_factory=set)

    def ask_for_style(
        self, artwork_id: str, missing: Missing, lists: Lists
    ) -> dict[str, str]:
        """Return what to ask before a work is saved without a style, and note that
        it was asked. Nothing when the work has one, when it was asked before, or when
        there are no styles to choose from."""
        if not missing.style or artwork_id in self.style:
            return {}
        if not may_use(lists, "style"):
            return {}
        self.style.add(artwork_id)
        return {"problem": NO_STYLE + (TAGS_AS_WELL if missing.tags else "")}

    def ask_for_tags(self, artwork_id: str, missing: Missing) -> dict[str, str]:
        """Return what to ask about a work that was saved without tags, and note that
        it was asked. Nothing when the work has some, or when it was asked before."""
        if not missing.tags or artwork_id in self.tags:
            return {}
        self.tags.add(artwork_id)
        return {"tags_missing": NO_TAGS}
