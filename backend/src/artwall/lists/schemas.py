"""What the routes of the lists accept."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    ValidationInfo,
    field_validator,
)

from artwall.catalog.lists.proposing.proposal import Proposal
from artwall.catalog.lists.proposing.proposed import ProposedEntry, ProposedLists
from artwall.catalog.saving.edit import MAX_LENGTHS
from artwall.core.codes import told
from artwall.core.form_input import problem, tidy_text
from artwall.languages.asked import AskedLanguage

MAX_NAME = MAX_LENGTHS["tags"]
MAX_DESCRIPTION = 2000


def checked_name(value: object) -> str:
    """Return a name as it is stored, or tell what is wrong with it."""
    name = tidy_text(value)
    if not name:
        raise problem(told("name-missing"))
    if len(name) > MAX_NAME:
        raise problem(told("text-too-long", most=MAX_NAME))
    return name


class NameInput(BaseModel):
    """A name of an entry."""

    model_config = ConfigDict(extra="forbid")

    name: str

    @field_validator("name", mode="before")
    @classmethod
    def _check_name(cls, value: object) -> str:
        return checked_name(value)


def checked_description(value: object) -> str:
    """Return what belongs in an entry as it is stored, or tell what is wrong."""
    description = tidy_text(value, line_breaks=True)
    if len(description) > MAX_DESCRIPTION:
        raise problem(told("text-too-long", most=MAX_DESCRIPTION))
    return description


class EntryInput(BaseModel):
    """An entry by its ID, because two can have one name."""

    model_config = ConfigDict(extra="forbid")

    id: StrictInt


class TypedInput(EntryInput):
    """What a user typed about an entry, in the language that the page was in then.
    Without one, it is the chosen one."""

    language: AskedLanguage | None = None


class AboutInput(TypedInput):
    """What belongs in an entry, and whether the Curator may use it. What is left
    out stays as it is."""

    description: str | None = None
    curator_may_use: bool | None = None

    @field_validator("description", mode="before")
    @classmethod
    def _check_description(cls, value: object) -> str | None:
        return None if value is None else checked_description(value)


class RenameInput(TypedInput):
    """A new name for an entry."""

    to: str

    @field_validator("to", mode="before")
    @classmethod
    def _check_to(cls, value: object) -> str:
        return checked_name(value)


class CombineInput(EntryInput):
    """The entry that another one goes on as, by its ID."""

    into: StrictInt

    @field_validator("into")
    @classmethod
    def _check_into(cls, value: int, info: ValidationInfo) -> int:
        if value == info.data.get("id"):
            raise problem(told("not-accepted"))
        return value


class ChosenInput(NameInput):
    """An entry of a proposal that the user keeps, with what belongs in it."""

    description: str = ""

    @field_validator("description", mode="before")
    @classmethod
    def _check_description(cls, value: object) -> str:
        return checked_description(value)


Chosen = Annotated[list[ChosenInput], Field(max_length=1_000)]


class ConfirmInput(BaseModel):
    """What the user keeps of the Curator's proposal, of each list."""

    model_config = ConfigDict(extra="forbid")

    styles: Chosen
    tags: Chosen
    collections: Chosen
    # The one in which the page had the proposal, which can have changed since.
    language: AskedLanguage | None = None


def proposed_payload(entry: ProposedEntry, first_name: str) -> dict[str, Any]:
    """Return a proposed entry as the API answers it, as it shows. First_name is what
    the Curator called it, which stays when it is translated."""
    payload = {**vars(entry), "first_name": first_name}
    del payload["translations"]
    return payload


def proposal_payload(shown: Proposal) -> dict[str, Any]:
    """Return a proposal as the API answers it, as it shows."""

    def entries(lists: ProposedLists) -> dict[str, Any]:
        return {
            f"{list_name}s": [proposed_payload(one, one.name) for one in entries]
            for list_name, entries in lists.items()
        }

    return {
        **entries(shown.lists),
        "left_out": entries(shown.left_out),
        "folders_seen": shown.folders_seen,
        "folders": shown.folders,
        "language": shown.language,
    }
