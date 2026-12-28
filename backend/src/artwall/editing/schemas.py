"""What the browser sends of a form with details."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import get_args

from pydantic import BaseModel, ConfigDict, ValidationInfo, field_validator

from artwall.artworks.record import ArtworkKind, ArtworkRecord
from artwall.artworks.work_texts import showing_in
from artwall.catalog.lists.artists.same_artist import (
    QuestionKind,
    SameArtist,
    SameArtistQuestion,
)
from artwall.catalog.saving.edit import FIRST_YEAR, LAST_YEAR, MAX_LENGTHS
from artwall.catalog.saving.texts import next_title
from artwall.core.codes import told
from artwall.core.form_input import problem, tidy_text
from artwall.languages.asked import AskedLanguage
from artwall.lookup.results.found_values import FoundInput

MAX_NAMES = 100


@dataclass(frozen=True)
class Terms:
    """What the checks depend on besides the values."""

    stored: ArtworkRecord | None
    title_may_be_empty: bool

    def accepts_no_title(self, language: str | None) -> bool:
        """Tell whether the title can be cleared in the language of the form. The only
        one cannot, unless the work can be called after its file."""
        if self.title_may_be_empty or self.stored is None:
            return self.title_may_be_empty
        stored = showing_in(self.stored, language or self.stored.shown_in)
        return next_title(stored) is not None

    def kept_names(self, field: str) -> tuple[str, ...]:
        """Return the tags or collections that are there already."""
        if self.stored is None:
            return ()
        return self.stored.tags if field == "tags" else self.stored.collections


class SameArtistInput(BaseModel):
    """What the user said yes to, as the question had it."""

    model_config = ConfigDict(extra="forbid")

    kind: QuestionKind
    artist: int
    other: int | None
    artist_name: str
    called: str

    def as_told(self) -> SameArtist:
        return SameArtist(
            self.kind, self.artist, self.other, self.artist_name, self.called
        )


class SameArtistQuestionOut(SameArtistInput):
    """Whether a name that is typed for an artist is of the same one."""

    other_works: int

    @classmethod
    def of(cls, question: SameArtistQuestion) -> SameArtistQuestionOut:
        return cls(**asdict(question.answer), other_works=question.other_works)


class SameArtistOut(BaseModel):
    """What there is to ask about a name that is typed for an artist, if anything."""

    question: SameArtistQuestionOut | None


class DetailsInput(BaseModel):
    """The details that a user changed. Those that are left out stay as they are."""

    model_config = ConfigDict(extra="forbid")

    # That of the form. Without it, it is the chosen one. It is first, because the check
    # of the title needs it.
    language: AskedLanguage | None = None
    title: str = ""
    artist: str | None = None
    year: int | None = None
    style: str | None = None
    # None follows the folder.
    kind: ArtworkKind | None = None
    description: str | None = None
    tags: tuple[str, ...] = ()
    collections: tuple[str, ...] = ()
    found: FoundInput = FoundInput()
    same_artist: SameArtistInput | None = None

    @field_validator("title", "artist", "style", "description", mode="before")
    @classmethod
    def _check_text(cls, value: object, info: ValidationInfo) -> str | None:
        field = info.field_name or ""
        text = "" if value is None else tidy_text(value, field == "description")
        if not text:
            if field != "title":
                return None
            terms: Terms = info.context
            if not terms.accepts_no_title(info.data.get("language")):
                raise problem(told("title-missing"))
        limit = MAX_LENGTHS.get(field)
        if limit and len(text) > limit:
            raise problem(told("text-too-long", most=limit))
        return text

    @field_validator("year", mode="before")
    @classmethod
    def _check_year(cls, value: object) -> int | None:
        if value is None:
            return None
        # Python counts True as a whole number.
        if type(value) is not int or not FIRST_YEAR <= value <= LAST_YEAR:
            raise problem(told("year-not-accepted", first=FIRST_YEAR, last=LAST_YEAR))
        return value

    @field_validator("kind", mode="before")
    @classmethod
    def _check_kind(cls, value: object) -> object:
        if value is not None and value not in get_args(ArtworkKind):
            raise problem(told("kind-not-accepted"))
        return value

    @field_validator("tags", "collections", mode="before")
    @classmethod
    def _check_names(cls, value: object, info: ValidationInfo) -> tuple[str, ...]:
        """Check new names. Those that the artwork has already may be anything."""
        if not isinstance(value, list):
            raise problem(told("names-expected"))
        terms: Terms = info.context
        field = info.field_name or ""
        kept = terms.kept_names(field)
        names = [name if name in kept else tidy_text(name) for name in value]
        limit = MAX_LENGTHS[field]
        if any(len(name) > limit and name not in kept for name in names):
            raise problem(told("name-too-long", most=limit))
        if len(names) > max(MAX_NAMES, len(kept)):
            raise problem(told("too-many-names", most=MAX_NAMES))
        return tuple(name for name in names if name)
