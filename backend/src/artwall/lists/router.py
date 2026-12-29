"""HTTP routes that read and change the lists of styles, tags, and collections."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException

from artwall.artworks.starter_lists import ListName
from artwall.catalog.lists.exceptions import (
    EntryExistsError,
    NoProposalError,
    UnknownEntryError,
)
from artwall.catalog.lists.proposing.replacing import Chosen, ChosenLists
from artwall.catalog.lists.shown import ListEntry
from artwall.catalog.lists.store import Lists, ListStore
from artwall.core.addresses import Addressed
from artwall.core.codes import refused
from artwall.core.form_input import validated
from artwall.lists.schemas import (
    AboutInput,
    CombineInput,
    ConfirmInput,
    NameInput,
    RenameInput,
    proposal_payload,
    proposed_payload,
)

# By their names in addresses and answers.
_LISTS: dict[str, ListName] = {
    "styles": "style",
    "tags": "tag",
    "collections": "collection",
}


def lists_payload(lists: Lists) -> dict[str, Any]:
    """Return the lists as the API answers them."""
    return {
        f"{list_name}s": [_entry_payload(entry) for entry in entries]
        for list_name, entries in lists.items()
    }


def _entry_payload(entry: ListEntry) -> dict[str, Any]:
    payload = asdict(entry)
    del payload["meant_by"]  # Only what the server compares names with.
    return payload


def _chosen(confirmed: ConfirmInput) -> ChosenLists:
    return {
        list_name: [
            Chosen(one.name, one.description)
            for one in getattr(confirmed, f"{list_name}s")
        ]
        for list_name in _LISTS.values()
    }


def _list_name(name: str) -> ListName:
    try:
        return _LISTS[name]
    except KeyError as error:
        raise refused(404, "list-not-there") from error


def _unknown(error: UnknownEntryError) -> HTTPException:
    return refused(404, "entry-not-there")


def _no_suggestion(error: UnknownEntryError) -> HTTPException:
    return refused(404, "suggestion-not-there")


def _exists(error: EntryExistsError) -> HTTPException:
    match error.list_name:
        case "style":
            return refused(409, "style-exists", name=error.name)
        case "tag":
            return refused(409, "tag-exists", name=error.name)
        case "collection":
            return refused(409, "collection-exists", name=error.name)


def create_list_router(store: ListStore, on_changed: Callable[[], None]) -> APIRouter:
    """Build the routes of the lists. What changes the artworks or the choices of
    the edit form is followed by open windows."""
    router = APIRouter(prefix="/api/lists", tags=["lists"])

    @router.get("")
    def read_lists() -> dict[str, Any]:
        """List every style, tag, and collection with how much uses it."""
        return lists_payload(store.lists())

    # Before the routes of one list, which would take its name for one.
    @router.get("/proposal")
    def read_proposal() -> dict[str, Any]:
        """Return the lists that the Curator proposed, if they wait for the user."""
        waiting = store.proposal()
        return {
            "proposal": waiting and proposal_payload(waiting),
            "suggestions": {
                f"{list_name}s": [proposed_payload(*one) for one in entries]
                for list_name, entries in store.suggestions().items()
            },
        }

    @router.delete("/proposal", status_code=204)
    def dismiss_proposal() -> None:
        """Go on with the lists as they are, in place of the proposal."""
        store.dismiss_proposal()

    @router.post("/proposal/changes")
    def proposal_changes(payload: Annotated[Any, Body()]) -> dict[str, int]:
        """Tell how many entries confirming what the user kept would change."""
        confirmed = validated(ConfirmInput, payload)
        return store.replacement(_chosen(confirmed), confirmed.language).counts()

    @router.post("/proposal/confirm")
    def confirm_proposal(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Replace the lists with what the user kept of the proposal. Entries that
        works or saved searches have, or that the user made or changed, stay."""
        confirmed = validated(ConfirmInput, payload)
        try:
            lists = store.confirm(_chosen(confirmed), confirmed.language)
        except NoProposalError as error:
            raise refused(409, "no-lists-suggested") from error
        on_changed()
        return lists_payload(lists)

    @router.post("/starter")
    def bring_back_starter_lists() -> dict[str, Any]:
        """Add the starter entries that are missing, with what belongs in them."""
        lists = store.bring_back_starter_entries()
        on_changed()
        return lists_payload(lists)

    @router.post("/suggestions/{list_name}")
    def add_suggestion(
        list_name: str, payload: Annotated[dict[str, Any], Body()]
    ) -> dict[str, Any]:
        """Add one of the Curator's suggestions to its list."""
        which = _list_name(list_name)
        suggestion = validated(NameInput, payload)
        try:
            lists = store.add_suggestion(which, suggestion.name)
        except UnknownEntryError as error:
            raise _no_suggestion(error) from error
        on_changed()
        return lists_payload(lists)

    @router.delete("/suggestions/{list_name}", status_code=204)
    def dismiss_suggestion(list_name: str, name: Addressed) -> None:
        """Dismiss one of the Curator's suggestions for good."""
        which = _list_name(list_name)
        suggestion = validated(NameInput, {"name": name})
        try:
            store.dismiss_suggestion(which, suggestion.name)
        except UnknownEntryError as error:
            raise _no_suggestion(error) from error

    @router.post("/{list_name}")
    def add_entry(
        list_name: str, payload: Annotated[dict[str, Any], Body()]
    ) -> dict[str, Any]:
        """Add a name to a list."""
        which = _list_name(list_name)
        entry = validated(NameInput, payload)
        try:
            lists = store.add(which, entry.name)
        except EntryExistsError as error:
            raise _exists(error) from error
        on_changed()
        return lists_payload(lists)

    @router.patch("/{list_name}")
    def describe_entry(
        list_name: str, payload: Annotated[dict[str, Any], Body()]
    ) -> dict[str, Any]:
        """Change what belongs in an entry, and whether the Curator may use it."""
        which = _list_name(list_name)
        about = validated(AboutInput, payload)
        try:
            return lists_payload(
                store.describe(
                    which,
                    about.id,
                    about.description,
                    about.curator_may_use,
                    about.language,
                )
            )
        except UnknownEntryError as error:
            raise _unknown(error) from error

    @router.post("/{list_name}/rename")
    def rename_entry(
        list_name: str, payload: Annotated[dict[str, Any], Body()]
    ) -> dict[str, Any]:
        """Rename an entry on every artwork and in saved searches."""
        which = _list_name(list_name)
        entry = validated(RenameInput, payload)
        try:
            lists = store.rename(which, entry.id, entry.to, entry.language)
        except UnknownEntryError as error:
            raise _unknown(error) from error
        except EntryExistsError as error:
            raise _exists(error) from error
        on_changed()
        return lists_payload(lists)

    @router.post("/{list_name}/combine")
    def combine_entries(
        list_name: str, payload: Annotated[dict[str, Any], Body()]
    ) -> dict[str, Any]:
        """Let an entry go on as another one, on every artwork and in saved searches."""
        which = _list_name(list_name)
        entry = validated(CombineInput, payload)
        try:
            lists = store.combine(which, entry.id, entry.into)
        except UnknownEntryError as error:
            raise _unknown(error) from error
        on_changed()
        return lists_payload(lists)

    @router.post("/{list_name}/keep-both")
    def keep_both_entries(
        list_name: str, payload: Annotated[dict[str, Any], Body()]
    ) -> dict[str, Any]:
        """Keep two entries of the same name apart, and never suggest again to combine
        them."""
        which = _list_name(list_name)
        both = validated(CombineInput, payload)
        try:
            return lists_payload(store.keep_both(which, both.id, both.into))
        except UnknownEntryError as error:
            raise _unknown(error) from error

    @router.delete("/{list_name}/unused")
    def remove_unused_entries(list_name: str) -> dict[str, Any]:
        """Remove every entry of a list that no artwork has."""
        lists = store.remove_unused(_list_name(list_name))
        on_changed()
        return lists_payload(lists)

    @router.delete("/{list_name}")
    def remove_entry(list_name: str, id: int) -> dict[str, Any]:
        """Remove an entry, and take it off every artwork and saved search."""
        which = _list_name(list_name)
        try:
            lists = store.remove(which, id)
        except UnknownEntryError as error:
            raise _unknown(error) from error
        on_changed()
        return lists_payload(lists)

    return router
