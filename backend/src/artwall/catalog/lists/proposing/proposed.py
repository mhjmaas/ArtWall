"""A style, tag, or collection that the Curator proposes, in the language in which it
wrote it, and in those into which it was translated since."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace

from artwall.artworks.starter_lists import ListName, find_starter
from artwall.languages.offered import ENGLISH


@dataclass(frozen=True)
class ProposedTexts:
    """The texts of a proposed entry in one language. None is one that nobody
    translated."""

    name: str | None = None
    description: str | None = None
    reason: str | None = None

    def with_more(self, given: ProposedTexts) -> ProposedTexts:
        """Return them with those that were given since."""
        return ProposedTexts(
            given.name or self.name,
            given.description or self.description,
            given.reason or self.reason,
        )


@dataclass(frozen=True)
class ProposedEntry:
    """A style, tag, or collection that the Curator proposes."""

    name: str
    # What belongs here, in a sentence.
    description: str
    # Why it fits the art, such as "From the folder By Style / Impressionism".
    reason: str
    # It is one of the starter lists'.
    starter: bool
    # The works for which the Curator suggested it while curating.
    works: int = 0
    # That of the name and the description. A starter entry has its name in the one in
    # which the Curator was asked to write, whatever it wrote about it.
    language: str = ENGLISH
    reason_language: str = ENGLISH
    # By language, beside the texts above.
    translations: Mapping[str, ProposedTexts] = field(default_factory=dict)

    def texts_in(self, list_name: ListName, language: str) -> ProposedTexts:
        """Return the texts that it has in a language, with None for what is missing. A
        starter entry brings its name, and its sentence unless the Curator wrote
        another one."""
        given = self.translations.get(language, ProposedTexts())
        is_its_own = self.language == language
        starter = find_starter(list_name, self.name) if self.starter else None
        name = self.name if is_its_own else given.name
        description = self.description if is_its_own else given.description
        if starter is not None and not is_its_own:
            name = starter.names[language]
            if self.description in starter.sentences.values():
                description = starter.sentences[language]
        reason = self.reason if self.reason_language == language else given.reason
        return ProposedTexts(
            name,
            description if self.description else "",
            reason if self.reason else "",
        )

    def shown_in(self, list_name: ListName, language: str) -> ProposedEntry:
        """Return it as it shows in a language. Its name and its description go
        together, so that both are in the language that it tells."""
        texts = self.texts_in(list_name, language)
        shown = self
        if texts.name is not None and texts.description is not None:
            shown = replace(
                shown,
                name=texts.name,
                description=texts.description,
                language=language,
            )
        if texts.reason is not None:
            shown = replace(shown, reason=texts.reason, reason_language=language)
        return shown


ProposedLists = dict[ListName, tuple[ProposedEntry, ...]]
