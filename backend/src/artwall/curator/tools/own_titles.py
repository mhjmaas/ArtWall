"""The titles by which a work of the user is told from others: the one place that
decides which count, for everything that compares them with those of a result.

A title that only the Curator translated is none of them, or its own words would prove
that a result is the same work. Artwall can have named the file after such a title. That
name stays when the work gets another title or artist, or when the user renames the
file, so the words of the translation in it count for nothing."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass

from artwall.artworks.file_titles import (
    named_by_curator,
    titles_given,
    titles_of_file,
)
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.words import has_word, words_of
from artwall.curator.tools.places import file_names_of


@dataclass(frozen=True)
class OwnTitle:
    """A title of the user's work, or the name of one of its files."""

    text: str
    in_file: bool = False
    """The file gives it."""
    is_file_name: bool = False
    """It is the whole name of the file."""
    by_curator: frozenset[str] = frozenset()
    """The words of the titles of the Curator after which the file was named."""

    def words(self) -> set[str]:
        """Return its words that say something, without those of the Curator."""
        return self.without_curators(words_of(self.text))

    def without_curators(self, words: Collection[str]) -> set[str]:
        """Return the words that the Curator did not bring. The name of a file can end
        in the middle of one, because it has no room for more."""
        return {
            word
            for word in words
            if not has_word(set(self.by_curator), word)
            and not any(one.startswith(word) for one in self.by_curator)
        }


def own_titles(record: ArtworkRecord) -> list[OwnTitle]:
    """Return what a source, a user, or the file calls a work, in any language, and the
    names of its files. What a sidecar or the picture itself tells is not from a name,
    so Artwall never wrote that."""
    noted = frozenset(
        word for title in named_by_curator(record) for word in words_of(title)
    )
    is_read = "title" in record.names_read
    return [
        *(OwnTitle(title) for title in titles_given(record)),
        *(
            OwnTitle(
                one.text,
                in_file=True,
                by_curator=noted if one.from_name or is_read else frozenset(),
            )
            for one in titles_of_file(record)
        ),
        *(
            OwnTitle(name, in_file=True, is_file_name=True, by_curator=noted)
            for name in file_names_of(record)
        ),
    ]
