"""What the routes of the lists accept."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

from artwall.catalog.saving.edit import MAX_LENGTHS
from artwall.core.codes import told
from artwall.core.form_input import problem, tidy_text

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


class AboutInput(NameInput):
    """What belongs in an entry, and whether the Curator may use it. What is left
    out stays as it is."""

    description: str | None = None
    curator_may_use: bool | None = None

    @field_validator("description", mode="before")
    @classmethod
    def _check_description(cls, value: object) -> str | None:
        return None if value is None else checked_description(value)


class RenameInput(NameInput):
    """A new name for an entry, and whether to combine it with one of that name."""

    to: str
    combine: bool = False

    @field_validator("to", mode="before")
    @classmethod
    def _check_to(cls, value: object) -> str:
        return checked_name(value)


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
