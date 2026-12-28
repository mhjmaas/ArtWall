"""What the Curator chooses from the user's lists: the entries that a task brings, and
checking the names that it chose or suggests."""

from __future__ import annotations

import re
from collections.abc import Iterable

from artwall.artworks.origins import Origin
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.catalog.lists.shown import by_any_name
from artwall.catalog.lists.store import Lists
from artwall.catalog.saving.choices import Choices, Part
from artwall.catalog.saving.curation import CURATOR, Suggested
from artwall.curator.curating.texts import MAX_ACCEPTED, fitted, listed, plain
from artwall.curator.exceptions import RefusedError
from artwall.curator.steps import NOT_ACCEPTED
from artwall.curator.tools.lists import PLURALS
from artwall.curator.writing import as_written
from artwall.lookup.results.found_text import shortened
from artwall.lookup.results.recent import FoundResult

MAX_NAME = 100
MAX_BELONGS = 300
# The parts of a work that are chosen from a list, in the order of the lists.
LIST_OF: dict[Part, ListName] = {
    "style": "style",
    "tags": "tag",
    "collections": "collection",
}
NO_SUCH_STYLE = (
    "“{name}” is not in the styles that you may use. Choose the closest one that is, or"
    " say in why_no_style why none fits. You can suggest a new one as well."
)
NOT_NEW = (
    "The {names} have “{name}” already, so Artwall left out your suggestion of it."
)
YOU_CAN = " You can choose it instead."
YOU_MAY_NOT = " You may not use it."
UNREADABLE = (
    "Artwall left out your suggestion “{text}”. Give each as “name: what belongs in"
    f" it”, with a name of at most {MAX_NAME} characters."
)
OWN_STYLE = (
    "The result that you gave as style_from is not the match, or names no style, so the"
    " style counts as your own choice."
)
# Between a name and what belongs there. Models write a dash too.
_BETWEEN = re.compile(r"\s*:\s*|\s+[-–—]\s+")


def without_empty_lists(lists: Lists, choices: Choices) -> Choices:
    """Return the choices without the parts that are chosen from a list in which the
    Curator may use nothing."""
    parts = frozenset(
        part
        for part in choices.parts
        if part not in LIST_OF or may_use(lists, LIST_OF[part])
    )
    return choices.only(parts)


def to_choose_from(lists: Lists, choices: Choices) -> dict[str, list[dict[str, str]]]:
    """Return the entries that the Curator may use, of the lists that the user asked
    it to choose from, as a task brings them."""
    return {
        PLURALS[list_name]: [
            {"name": entry.name, "what_belongs_here": entry.description}
            for entry in lists[list_name]
            if entry.curator_may_use
        ]
        for part, list_name in LIST_OF.items()
        if part in choices.parts
    }


def may_use(lists: Lists, list_name: ListName) -> dict[str, str]:
    """Return the names that the Curator may use as they show, by the keys of every name
    that means one of them."""
    usable = [entry for entry in lists[list_name] if entry.curator_may_use]
    return {key: entry.name for key, entry in by_any_name(usable).items()}


def the_style(lists: Lists, given: str) -> str:
    """Return a style as the user's list spells it, or refuse one that the Curator may
    not use: Artwall cannot tell which is the closest."""
    style = may_use(lists, "style").get(name_key(given))
    if style is None:
        name = shortened(plain(given), MAX_NAME)
        raise RefusedError(NOT_ACCEPTED, NO_SUCH_STYLE.format(name=name))
    return style


def usable(
    lists: Lists, list_name: ListName, given: Iterable[str]
) -> tuple[tuple[str, ...], list[str]]:
    """Return names as the user's list spells them, without those that the Curator may
    not use, and what to tell about those."""
    allowed = may_use(lists, list_name)
    names = dict.fromkeys(given)
    unknown = [
        f"“{shortened(plain(name), MAX_NAME)}”"
        for name in names
        if name_key(name) not in allowed
    ]
    left_out = []
    if unknown:
        are, them = ("is", "it") if len(unknown) == 1 else ("are", "them")
        left_out.append(
            f"{listed(unknown)} {are} not in the {PLURALS[list_name]} that you may use,"
            f" so Artwall left {them} out."
        )
    known = (allowed[name_key(name)] for name in names if name_key(name) in allowed)
    return tuple(dict.fromkeys(known)), left_out


def suggested(
    lists: Lists, list_name: ListName, given: Iterable[str], language: str
) -> tuple[list[Suggested], list[str]]:
    """Return new entries for a list, each given as its name with what belongs there,
    without those that the list has or that cannot be read, and what to tell about
    those. The language is the one to write in."""
    entries = by_any_name(lists[list_name])
    new, left_out = [], []
    for text in given:
        name, *belongs = _BETWEEN.split(plain(text[:MAX_ACCEPTED]), maxsplit=1)
        entry = entries.get(name_key(name))
        if entry is not None:
            # The task does not tell of the entries that are switched off.
            told = NOT_NEW.format(names=PLURALS[list_name], name=entry.name)
            left_out.append(told + (YOU_CAN if entry.curator_may_use else YOU_MAY_NOT))
        elif not name or len(name) > MAX_NAME or not any(belongs):
            # A part of a name is another name.
            left_out.append(UNREADABLE.format(text=shortened(plain(text), MAX_NAME)))
        else:
            description = as_written(belongs[0], language)
            new.append(Suggested(list_name, name, fitted(description, MAX_BELONGS)))
    return new, left_out


def style_origin(
    style: str, style_from: str | None, match: FoundResult | None
) -> tuple[Origin, str]:
    """Return the origin of a style: the match when it names the style, or one that the
    Curator mapped to it, and else the Curator. With it comes what to tell when that is
    not the result that the Curator gave."""
    named = match.result.style if match else None
    is_mapped = match is not None and style_from == match.reference
    if match and named and (is_mapped or name_key(named) == name_key(style)):
        return match.origin, ""
    return CURATOR, OWN_STYLE if style_from else ""
