"""What one task translates of a work, and what it has of that so far."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import get_args

from artwall.artworks.reasons import Reason
from artwall.artworks.record import ArtworkRecord, WorkPart
from artwall.artworks.texts import Text, is_missing, text_to_translate
from artwall.artworks.work_reasons import Where, reasons_of
from artwall.artworks.work_texts import texts_of
from artwall.catalog.translating.translated import (
    LongPart,
    Translated,
    TranslatedReason,
    TranslatedText,
)
from artwall.curator.curating.naming.titles import (
    GivenTitle,
    SettledTitle,
    settled_title,
)
from artwall.languages.offered import NOT_KNOWN
from artwall.languages.showing import language_to_show
from artwall.languages.telling import language_of
from artwall.lookup.results.recent import FoundResult

LONG_PARTS: tuple[LongPart, ...] = get_args(LongPart)


@dataclass(frozen=True)
class ReasonToTranslate:
    """A short reason that is missing in a language."""

    where: Where
    language: str
    """That of the words to translate."""
    original: Reason

    @property
    def text(self) -> str:
        """The words to translate."""
        return self.original[self.language]


@dataclass
class Translation:
    """The translation of one work into a language, while its task runs."""

    language: str
    known: ArtworkRecord | None = None
    """The work as the Curator may know it, once its task read it."""
    title: str = ""
    """The title that the Curator still has to translate."""
    texts: dict[LongPart, tuple[str, Text]] = field(default_factory=dict)
    """The description and the notes that it still has to translate, each with its
    language, which can be not known."""
    reasons: dict[int, ReasonToTranslate] = field(default_factory=dict)
    """The reasons likewise, by the numbers that the model gets."""
    done: Translated = field(default_factory=Translated)
    """What is accepted, which is kept whatever becomes of the rest."""
    hidden: tuple[WorkPart, ...] = ()
    """What is missing, but the Curator may not hear of."""
    results: tuple[FoundResult, ...] = ()
    """What the sources have that is this work, for its title."""
    silent: str | None = None
    """The name of a source that did not answer, so that nobody makes up a title."""
    again: frozenset[str] = frozenset()
    """The parts that are made again, which it sees as missing."""
    without_language: dict[str, str] = field(default_factory=dict)
    """What it gave without the language of the original, for which it was asked
    once."""

    @property
    def is_done(self) -> bool:
        """Whether nothing is left for the Curator."""
        return not self.left

    def forget(self) -> None:
        """Forget all of it, because the task starts again."""
        self.title, self.texts, self.reasons = "", {}, {}
        self.done, self.hidden = Translated(), ()
        self.results, self.silent = (), None
        self.known, self.without_language = None, {}
        self.again = frozenset()

    def look_up(self, known: ArtworkRecord, stored: ArtworkRecord) -> None:
        """Look up what a work lacks now, but for its title, given as the Curator knows
        it and as it is stored, both without what is made again."""
        self.known = known
        self.done = replace(self.done, again=self.again)
        for part in LONG_PARTS:
            if found := text_to_translate(texts_of(known, part), self.language):
                self._add(part, *found)
        for number, (where, reason) in enumerate(reasons_of(known).items(), 1):
            shown = language_to_show(reason, self.language)
            if shown is not None and shown != self.language:
                self.reasons[number] = ReasonToTranslate(where, shown, reason)
        self.hidden = tuple(
            part
            for part in LONG_PARTS
            if is_missing(texts_of(stored, part), self.language)
            and not is_missing(texts_of(known, part), self.language)
        )

    def _add(self, part: LongPart, place: str, original: Text) -> None:
        """Add a text, unless it is in the language itself, which most tell by their
        words."""
        language = language_of(original.text) if place == NOT_KNOWN else place
        if language == self.language:
            self.accept_text(part, original, language, None)
        else:
            self.texts[part] = language, original

    def accept_text(
        self,
        part: LongPart,
        original: Text,
        made_from: str,
        text: str | None,
        *,
        is_done: bool = True,
    ) -> None:
        """Take over the translation of a text, or that it needs none. It can be right
        while the Curator still has to tell something about it."""
        if is_done:
            self.texts.pop(part, None)
        texts = {**self.done.texts, part: TranslatedText(original, made_from, text)}
        self.done = replace(self.done, texts=texts)

    def accept_reason(self, number: int, text: str) -> None:
        """Take over the translation of a reason."""
        one = self.reasons.pop(number)
        translated = TranslatedReason(one.original, text)
        reasons = {**self.done.reasons, one.where: translated}
        self.done = replace(self.done, reasons=reasons)

    def settle(self, given: GivenTitle) -> SettledTitle:
        """Return the titles that the work gets by what the sources have, and by what
        the Curator gave, if anything."""
        assert self.known is not None  # The task reads the work first.
        return settled_title(
            self.known, self.results, given, self.language, again=False
        )

    def accept_title(self, settled: SettledTitle, *, is_done: bool = True) -> None:
        """Take over what is settled about the title, by a source or the Curator. Once
        the work has one, the Curator is not asked for it any more, and neither when a
        source that can have it did not answer."""
        self.done = replace(self.done, title=settled.settled)
        is_wanted = settled.lacks_title and self.silent is None
        self.title = settled.original if is_wanted or not is_done else ""

    @property
    def left(self) -> list[str]:
        """The names of what the Curator still has to translate."""
        title = ["title"] if self.title else []
        return [*title, *self.texts, *(f"reason {one}" for one in self.reasons)]
