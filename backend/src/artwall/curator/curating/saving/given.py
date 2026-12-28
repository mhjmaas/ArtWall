"""What the Curator gives to save the details of a work, as its tool asks for it.

All of it is text or a list of texts, because a program in Code Mode cannot make a value
of any other kind. The limits are told in words, and checked by hand: Code Mode shows
only the words, and a limit that Pydantic checks would use up the tries of the tool.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from artwall.artworks.starter_lists import ListName
from artwall.curator.curating.saving.artist_names import ANOTHER
from artwall.curator.tools.references import Reference

MAX_NOTES = 600
MAX_DESCRIPTION = 500
MOST_CONSIDERED = 10
NEW_ONES = (
    "New {names} that would suit the work and that the lists lack, each as “name: what"
    " belongs in it”, such as “{example}”."
)


def _as_list(given: Any) -> Any:
    """Return a single text as a list of one, as small models give it."""
    return [given] if isinstance(given, str) else given


# Shown as a text or a list of texts, because Code Mode checks what a program gives by
# what is shown.
Texts = Annotated[
    list[str] | None,
    BeforeValidator(_as_list, json_schema_input_type=str | list[str] | None),
]


class Given(BaseModel):
    """The details to save."""

    # The model hears that there are no other inputs. One that it gives anyway is left
    # out, and told: refusing it would use up the tries of the tool.
    model_config = ConfigDict(
        extra="allow", json_schema_extra={"additionalProperties": False}
    )

    verdict: Literal["the same work", "no clear match"]
    notes: str = Field(
        description="For the user, in plain words: what you found, and why. At most"
        f" {MAX_NOTES} characters. Leave out which sources did not answer, because"
        " Artwall adds that itself."
    )
    result: Reference | None = Field(
        None, description="The reference of the result that is the same work."
    )
    description: str | None = Field(
        None,
        description=f"Two to four sentences, at most {MAX_DESCRIPTION} characters, that"
        " say only what a text about the work tells.",
    )
    description_from: Reference | None = Field(
        None, description="The reference of that text."
    )
    style: str | None = Field(
        None, description="One name from the styles in the lists."
    )
    style_from: Reference | None = Field(
        None,
        description="Only when the result that is the same work names a style that"
        " belongs to this one: the reference of that result.",
    )
    why_no_style: str | None = Field(
        None,
        description="Only when not even the closest style in the lists fits: why, in a"
        " few plain words. Artwall adds it to your notes.",
    )
    tags: Texts = Field(None, description="Names from the tags in the lists.")
    collections: Texts = Field(
        None, description="Names from the collections in the lists."
    )
    new_styles: Texts = Field(
        None,
        description=NEW_ONES.format(
            names="styles", example="Pointillism: Painted in small dots of pure colour"
        ),
    )
    new_tags: Texts = Field(None, description="New tags, in the same form.")
    new_collections: Texts = Field(
        None, description="New collections, in the same form."
    )
    considered: Texts = Field(
        None,
        description="Only for “no clear match”: the closest results, at most"
        f" {MOST_CONSIDERED}, each as “reference: why it is another work”, such as"
        " “…: Same place, other boats”.",
    )
    title: str | None = Field(
        None,
        description="Only when the work lacks a title in the language that you write"
        " in: without a match, or when the result has none. What the label in a museum"
        " would say there: a title that a source or the file has, the original one when"
        " people leave it as it is, or a translation.",
    )
    title_language: str | None = Field(
        None,
        description="With title: the language of the original one, which is that of the"
        " result, or without a match that of the user's file, as a code such as “de”.",
    )
    artist_name: str | None = Field(
        None,
        description="Only when Artwall asked for it, or without a match: the name of"
        " the artist as people write it in the language that you write in.",
    )
    artist_as: str | None = Field(
        None,
        description="Only when Artwall asked which artist of the user's art it is: one"
        f" of the names that it listed, or “{ANOTHER}”.",
    )
    why_not_the_same: str | None = Field(
        None,
        description="Only when Artwall recognized the work in a result, and you looked"
        " again and are sure that it is another work: why, in a few plain words, such"
        " as “The boats are on the other side”. Artwall adds it to your notes.",
    )

    @property
    def new_entries(self) -> dict[ListName, list[str] | None]:
        """What it suggests for each of the lists."""
        return {
            "style": self.new_styles,
            "tag": self.new_tags,
            "collection": self.new_collections,
        }

    @property
    def unknown_inputs(self) -> list[str]:
        """The names of the inputs that do not exist. The ID of the work is none of
        them, because it loses nothing: there is only one work to save."""
        return [name for name in self.model_extra or {} if name != "id"]

    @property
    def is_match(self) -> bool:
        """Whether the Curator found the work in a result."""
        return self.verdict == "the same work"
