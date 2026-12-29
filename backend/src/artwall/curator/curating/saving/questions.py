"""Asking the Curator again before a work is saved: for a style and tags when it would
end up without them, about a picture that Artwall recognized, to search the web first,
which artist of the user's art a match is by, for a text that came in another language,
and for what the work is called in the language of the Curator.

What a work ends up with is what saving would make of it, by the rules of the catalog.
Each is asked for once in a task, and all that is known at once, so that a task
always comes to its end. Which artist it is, is asked once for each name.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from typing import Literal

from fastapi.concurrency import run_in_threadpool

from artwall.artworks.origins import FILE
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import name_key
from artwall.catalog.lists.store import Lists
from artwall.catalog.saving.curation import Curation, apply_curation
from artwall.catalog.saving.what_stays import why_it_stays
from artwall.curator.curating.choosing import may_use
from artwall.curator.curating.matching.overruled import (
    about_another_picture,
    about_overruled,
    overruled,
)
from artwall.curator.curating.naming.question import (
    SAVED_WITHOUT,
    to_choose_from,
    what_to_ask,
)
from artwall.curator.curating.naming.settling import CalledIn
from artwall.curator.curating.saving.artist_names import WhichArtist
from artwall.curator.curating.saving.checking import Checked
from artwall.curator.curating.saving.given import Given
from artwall.curator.curating.task_work import Work
from artwall.curator.texts import plain
from artwall.curator.tools.lists import PLURALS
from artwall.curator.workbench import Workbench
from artwall.curator.writing import as_written, called, in_another_language, named
from artwall.languages.telling import Stray
from artwall.lookup.results.recent import FoundResult

NO_STYLE = (
    "This work would have no style. Save the details again with everything else the"
    " same, and with the closest style in the lists as style."
)
NO_STYLE_EITHER = (
    "The work would also have no style. Give the closest style in the lists as style"
    " when you save again."
)
HOW_TO_CHOOSE = (
    " A new style that you suggest only waits for the user, so choose the closest one as"
    " well. Only when not even that one fits, say why in why_no_style."
)
TAGS_AS_WELL = "Choose the tags that fit as well."
NO_TAGS = (
    "This work has no tags that say something about it, and nearly every work has at"
    " least one that fits: the subject, the place, the season or time of day, or the"
    " technique. Save the details again with everything else the same, and with the tags"
    " in the lists that fit, but none that the user removed. If none fits, leave it at"
    " this."
)
IN_ITS_LANGUAGE = "Write these in {language}: {texts}."
SAVED_IN_ANOTHER = (
    " Save the details again with everything else the same, and with these in"
    " {language}. Artwall only takes over those texts."
)
WEB_FIRST = (
    "You did not search the web yet, and it may have this work. Search it with"
    " search_web before you say “no clear match”. When that finds nothing either, save"
    " the details again with everything else the same."
)


@dataclass(frozen=True)
class Unsettled:
    """What is open about a work with the details that are to be saved."""

    gives_up: bool
    """The Curator found no match, although it was to look for one."""
    not_confirmed: bool
    """The work would end up with a match that no picture confirmed."""
    no_style: bool
    """It would end up without a style, although the Curator was to look at it."""
    why_no_style: str
    """What the Curator said about that."""
    no_tags: bool
    """It would end up without tags that say something about it, although the Curator
    was to look at them and has some to choose from."""
    language: str
    """The one to write in."""
    in_another_language: Sequence[tuple[str, Stray]]
    """The texts that the Curator wrote in another one, by the inputs that it gave them
    as."""
    artist: WhichArtist
    called: CalledIn
    """What the work and its artist are called, as far as that is settled."""
    recognized: Sequence[FoundResult]
    """The results in which Artwall recognized it, while the Curator found no match or
    gave one that no picture confirmed."""
    in_another_picture: str
    """What to ask when Artwall recognized it in another picture than that of the match,
    although it compared that too."""
    web: Literal["not searched", "spent", ""]
    """When the work is given up: that the web can still be searched, or that it was not
    because the searches of the month are used up."""
    silent: Sequence[str]
    """The sources that did not answer for a work that is given up, and the service that
    searches the web."""


async def unsettled(
    workbench: Workbench, work: Work, given: Given, details: Checked
) -> Unsettled:
    """Return what is open about a work, by the rules of saving."""
    curation, choices, stored = details.curation, work.choices, work.stored
    switched_off = await run_in_threadpool(workbench.library.catalog.lists.switched_off)
    after = apply_curation(stored, curation, choices, switched_off=switched_off)
    gives_up = work.is_looked_up and details.match is None
    in_doubt = gives_up or (work.is_looked_up and curation.match_not_confirmed)
    stays = why_it_stays(stored, "style", choices, curation.status) is not None
    no_style = not after.style and not stays
    why_no_style = plain(given.why_no_style or "") if no_style else ""
    why_no_style = as_written(why_no_style, workbench.language)
    silent = workbench.unanswered.silent(work.known.id) if gives_up else []
    if gives_up and workbench.web.silent:
        silent.append(workbench.web.silent)
    return Unsettled(
        gives_up=gives_up,
        not_confirmed=after.match_not_confirmed,
        no_style=no_style,
        why_no_style=why_no_style,
        no_tags="tags" in choices.parts and _lacks_tags(work, curation, after),
        language=workbench.language,
        in_another_language=in_another_language(
            _texts_in(
                curation, why_no_style, given.why_not_the_same if gives_up else ""
            ),
            workbench.language,
        ),
        artist=details.artist,
        called=details.called,
        recognized=overruled(workbench, work.known) if in_doubt else (),
        in_another_picture=about_another_picture(workbench, work.known, details.match),
        web=await _web(workbench) if gives_up else "",
        silent=silent,
    )


def _texts_in(
    curation: Curation, why_no_style: str, why_not_the_same: str | None
) -> Iterator[tuple[str, str]]:
    """Return what the Curator wrote for the user, by the inputs that it gave it as."""
    if "description" in curation.fields:
        yield "description", str(curation.fields["description"][0])
    yield "notes", curation.notes
    yield "why_no_style", why_no_style
    yield "why_not_the_same", plain(why_not_the_same or "")
    for candidate in curation.candidates:
        yield from (("considered", why) for why in candidate.why.values())
    for one in curation.suggestions:
        yield f"new_{PLURALS[one.list_name]}", one.description


def _lacks_tags(work: Work, curation: Curation, after: ArtworkRecord) -> bool:
    # A tag from the file says nothing about the picture, unless the Curator chose it.
    chosen = {name_key(name) for name in curation.tags}
    says_something = any(
        name_key(name) in chosen or after.origins.tags.get(name, FILE) != FILE
        for name in after.tags
    )
    removed = {name_key(name) for name in work.stored.removed_tags}
    return not says_something and not all(
        name_key(name) in removed for name in may_use(work.lists, "tag").values()
    )


async def _web(workbench: Workbench) -> Literal["not searched", "spent", ""]:
    web = workbench.web
    state = await run_in_threadpool(workbench.library.web.state)
    if state == "ready" and web.offered and not web.tried:
        return "not searched"
    return "spent" if state == "spent" and not web.searched else ""


@dataclass
class Questions:
    """What the Curator was asked about the work of its task."""

    to_write_again: int = 0
    """How many texts it was asked to write again in its language, for a report."""
    _asked: set[tuple[str, str]] = field(default_factory=set)

    def _is_new(self, question: str, name: str = "") -> bool:
        """Tell whether something was not asked before, and note that it is now."""
        key = (question, name)
        is_new = key not in self._asked
        self._asked.add(key)
        return is_new

    @property
    def asked_for_tags(self) -> bool:
        """Whether it was asked for tags for a work that was saved without them."""
        return ("tags", "") in self._asked

    def before_saving(
        self, about: Unsettled, lists: Lists, *, sees_pictures: bool
    ) -> dict[str, object]:
        """Return what to ask before the work is saved, or nothing when none of it is
        new."""
        told: dict[str, object] = {}
        problems: list[str] = []
        if about.recognized:
            # A model can give another result first, and then give the work up.
            if self._is_new("gives up" if about.gives_up else "better match"):
                told = about_overruled(
                    about.recognized,
                    gives_up=about.gives_up,
                    sees_pictures=sees_pictures,
                )
                problems.append(str(told["problem"]))
        elif about.web == "not searched" and self._is_new("web"):
            problems.append(WEB_FIRST)
        elif about.in_another_picture and self._is_new("another picture"):
            problems.append(about.in_another_picture)
        # By the name, because a second match can be by somebody else.
        if about.artist.is_open and self._is_new("artist", name_key(about.artist.name)):
            question = about.artist.question()
            told |= question
            problems.append(str(question["problem"]))
        no_reason = about.no_style and not about.why_no_style
        if no_reason and may_use(lists, "style") and self._is_new("style"):
            no_style = NO_STYLE_EITHER if problems else NO_STYLE
            problems.append(no_style + HOW_TO_CHOOSE)
        if problems and about.no_tags:
            problems.append(TAGS_AS_WELL)
        if problems and about.in_another_language and self._is_new("language"):
            self.to_write_again = len(about.in_another_language)
            problems.append(_in_its_language(about))
        names = what_to_ask(about.called, about.language)
        if problems and names and self._is_new("names"):
            told |= to_choose_from(about.called)
            problems.append(names)
        return {**told, "problem": " ".join(problems)} if problems else {}

    def after_saving(self, about: Unsettled) -> dict[str, object]:
        """Return what to ask about a work that was saved without tags, without a title
        in its language, or with a text in another one, or nothing when it was asked
        before. The work is kept as it is meanwhile, so that it never loses its match
        for this."""
        asked: dict[str, object] = {}
        if about.no_tags and self._is_new("tags"):
            asked["tags_missing"] = NO_TAGS
        if about.in_another_language and self._is_new("language"):
            self.to_write_again = len(about.in_another_language)
            again = SAVED_IN_ANOTHER.format(language=called(about.language))
            asked["in_another_language"] = _in_its_language(about) + again
        if about.called.is_open and self._is_new("names"):
            names = what_to_ask(about.called, about.language)
            asked["name_missing"] = names + SAVED_WITHOUT
            asked |= to_choose_from(about.called)
        return asked


def _in_its_language(about: Unsettled) -> str:
    return IN_ITS_LANGUAGE.format(
        language=called(about.language), texts=named(about.in_another_language)
    )
