"""The tool with which the Curator proposes the lists. It keeps the rules of a
proposal, so that no answer of the model gets around them."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from pydantic_ai import RunContext

from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import (
    ListName,
    find_starter,
    starter_entries,
)
from artwall.catalog.lists.entries import LIST_NAMES
from artwall.catalog.lists.proposing.proposal import Proposal
from artwall.catalog.lists.proposing.proposed import ProposedEntry, ProposedLists
from artwall.core.codes import told
from artwall.core.text import tidy_name
from artwall.curator.exceptions import RefusedError
from artwall.curator.lists.another_language import another_language_in
from artwall.curator.lists.coverage import Coverage, coverage_of
from artwall.curator.steps import Step
from artwall.curator.tools.answers import Answer
from artwall.curator.tools.lists import PLURALS
from artwall.curator.workbench import Workbench
from artwall.curator.writing import as_written
from artwall.languages.telling import written_in

NOT_ACCEPTED = Step(
    told("lists-not-accepted"),
    "The suggestion did not pass Artwall’s check, so the Curator corrects it",
)


class EntryInput(BaseModel):
    """A style, tag, or collection as the model proposes it."""

    name: Annotated[str, Field(max_length=200)]
    what_belongs_here: Annotated[
        str,
        Field(
            max_length=2_000,
            description="One sentence, as you would say it to a person. A starter"
            " entry keeps its own when you leave this empty.",
        ),
    ] = ""
    reason: Annotated[
        str,
        Field(
            max_length=500,
            description="Why it suits the art, such as “From the folder By"
            " Style/Impressionism, 1,240 works”.",
        ),
    ] = ""


class CollectionInput(EntryInput):
    """A collection, with the folders that its works are in."""

    folders: Annotated[
        list[Annotated[str, Field(max_length=2_000)]],
        Field(max_length=200, description="The folders that its works are in."),
    ] = []


Entries = Annotated[list[EntryInput], Field(max_length=500)]
Collections = Annotated[list[CollectionInput], Field(max_length=500)]


@dataclass
class Accepted:
    """What the tool accepted, which a task hands on once it ends."""

    proposal: Proposal | None = None
    asked_for_language: bool = False
    """Whether the Curator was asked for entries in the language to write in."""

    def forget(self) -> None:
        """Forget it, because the task starts again."""
        self.proposal, self.asked_for_language = None, False


def _works(count: int) -> str:
    return f"{count:,} work{'s' if count != 1 else ''}"


def _looked_into(coverage: Coverage) -> str:
    return (
        f"{coverage.folders_seen} of {coverage.folders} folders, which hold"
        f" {coverage.percent}% of the art"
    )


def _sizes(lists: ProposedLists) -> str:
    """Tell how many entries each list has, as in "52 styles, 96 tags and 1
    collection"."""
    sizes = [
        f"{len(lists[name])} {PLURALS[name] if len(lists[name]) != 1 else name}"
        for name in LIST_NAMES
    ]
    return f"{sizes[0]}, {sizes[1]} and {sizes[2]}"


def _not_yet(coverage: Coverage) -> str:
    """Say how far the task is, and where most of the art still is."""
    largest = ", ".join(
        f"{folder['folder'] or 'the art root'} ({_works(folder['count'])})"
        for folder in coverage.largest_unseen
    )
    return (
        f"You have looked into {_looked_into(coverage)}. Look into folders that hold"
        " more than half of the art first, then propose again. The largest folders"
        f" that you have not looked into: {largest}."
    )


# At most this many entries of each list.
MOST_ENTRIES: dict[ListName, int] = {"style": 60, "tag": 120, "collection": 30}

ACCEPTED = (
    "Thank you. The user will look through it and decide. You are done, unless you"
    " want to propose it again in full."
)


def _proposed(
    list_name: ListName, given: list[EntryInput], language: str
) -> tuple[ProposedEntry, ...]:
    """Return the entries of a list. A starter entry, which the model can give in any
    language, has its name in that of the lists, and its sentence unless the model gave
    one."""
    entries: dict[str, ProposedEntry] = {}
    for one in given:
        name = tidy_name(one.name)
        starter = find_starter(list_name, name)
        if starter:
            name = starter.names[language]
        if name_key(name) in entries:
            continue
        own = as_written(one.what_belongs_here.strip(), language)
        description = own or (starter.sentences[language] if starter else "")
        reason = as_written(one.reason.strip(), language)
        if not name_key(name):
            raise RefusedError(NOT_ACCEPTED, "Give every entry a name.")
        if not description or not reason:
            raise RefusedError(
                NOT_ACCEPTED, f"Say what belongs in “{name}”, and why it suits the art."
            )
        entries[name_key(name)] = ProposedEntry(
            name=name,
            description=description,
            reason=reason,
            starter=starter is not None,
            language=written_in(own, language),
            reason_language=written_in(reason, language),
        )
    return tuple(entries.values())


def _left_out(lists: ProposedLists, language: str) -> ProposedLists:
    """Return the starter entries that a proposal leaves out."""
    left_out: ProposedLists = {}
    for list_name, starters in starter_entries().items():
        proposed = {name_key(entry.name) for entry in lists[list_name]}
        left_out[list_name] = tuple(
            ProposedEntry(
                one.names[language],
                one.sentences[language],
                "",
                starter=True,
                language=language,
                reason_language=language,
            )
            for one in starters
            if name_key(one.names[language]) not in proposed
        )
    return left_out


def _check_sizes(given: dict[ListName, list[EntryInput]]) -> None:
    """Refuse a list that is longer than it may be."""
    over = [
        f"{len(given[name])} {PLURALS[name]}"
        for name in LIST_NAMES
        if len(given[name]) > MOST_ENTRIES[name]
    ]
    if over:
        most = ", ".join(
            f"{MOST_ENTRIES[name]} {PLURALS[name]}" for name in LIST_NAMES[:-1]
        )
        raise RefusedError(
            NOT_ACCEPTED,
            f"Propose at most {most}, and {MOST_ENTRIES['collection']} collections."
            f" This proposal has {' and '.join(over)}.",
        )


def _repeated_folder(given: CollectionInput, art_folders: list[str]) -> str | None:
    """Return the folder that a collection only repeats, if it does: the one folder
    that it names among several, or the folder whose name it has."""
    named = {folder for folder in given.folders if folder in art_folders}
    if len(named) != 1:
        return None
    [folder] = named
    if len(art_folders) > 1 or name_key(folder.rpartition("/")[2]) == name_key(
        given.name
    ):
        return folder
    return None


def _check_collections(
    collections: list[CollectionInput], art_folders: list[str]
) -> None:
    """Refuse a collection that only repeats one folder: it is a theme across them."""
    for given in collections:
        if not given.folders:
            raise RefusedError(
                NOT_ACCEPTED,
                f"Say which folders the works of the collection “{given.name}” are in.",
            )
        folder = _repeated_folder(given, art_folders)
        if folder is not None:
            raise RefusedError(
                NOT_ACCEPTED,
                f"The collection “{given.name}” only repeats the folder {folder}."
                " A collection is a theme across folders, such as “Harbours and"
                " boats”. Name the folders that its works are in, or leave it out.",
            )


def propose_lists_tool(
    accepted: Accepted,
) -> Callable[..., Awaitable[Answer]]:
    """Return the tool, which keeps the proposal that it accepts in accepted."""

    async def propose_lists(
        ctx: RunContext[Workbench],
        styles: Entries,
        tags: Entries,
        collections: Collections,
    ) -> Answer:
        """Propose the complete lists of styles, tags, and collections, which
        replace the user's lists once they confirm them. It is refused until you
        have looked into folders that together hold most of the art."""
        library = ctx.deps.library
        folders = await run_in_threadpool(library.catalog.curators_art.folders)
        # What it is told of its lists can name any of them.
        ctx.deps.tells_of_folders(folder["folder"] for folder in folders)
        coverage = coverage_of(folders, ctx.deps.seen)
        if not coverage.most:
            raise RefusedError(NOT_ACCEPTED, _not_yet(coverage))
        given = {"style": styles, "tag": tags, "collection": collections}
        _check_sizes(given)
        _check_collections(collections, [folder["folder"] for folder in folders])
        language = ctx.deps.language
        lists = {name: _proposed(name, given[name], language) for name in LIST_NAMES}
        accepted.proposal = Proposal(
            lists,
            _left_out(lists, language),
            coverage.folders_seen,
            coverage.folders,
            language,
        )
        value = {"accepted": ACCEPTED, "looked_into": _looked_into(coverage)}
        in_another = another_language_in(lists, language)
        # It is kept already, because a second one can fail.
        if in_another and not accepted.asked_for_language:
            accepted.asked_for_language = True
            value["in_another_language"] = in_another
        step = Step(
            told(
                "lists-suggested",
                styles=len(lists["style"]),
                tags=len(lists["tag"]),
                collections=len(lists["collection"]),
            ),
            f"Suggested {_sizes(lists)}",
        )
        return Answer(value, (step,))

    return propose_lists
