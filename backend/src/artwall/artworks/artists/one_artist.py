"""What becomes of the names of an artist when a source tells more of them, and when two
artists turn out to be one. Nothing here can be undone by a user, so in doubt two artists
stay two."""

from __future__ import annotations

from dataclasses import replace

from artwall.artworks.artists.names import is_shouted, written_out
from artwall.artworks.artists.told import ToldArtist
from artwall.artworks.origins import CURATOR, USER
from artwall.artworks.search_text import name_key
from artwall.artworks.texts import (
    Text,
    Texts,
    language_shown,
    text_to_show,
    united,
    with_language_told,
    with_text,
)
from artwall.languages.offered import ENGLISH, NOT_KNOWN

Names = dict[str, Text]


def given_by_others(names: Texts) -> Names:
    """Return the names that somebody else than the Curator gave, by language. What only
    the Curator made of a name never tells who an artist is."""
    return {
        language: one
        for language, one in names.items()
        if one.text and one.origin.type != "curator"
    }


def names_given(names: Texts) -> list[str]:
    """Return those names alone."""
    return [one.text for one in given_by_others(names).values()]


def is_users(name: Text | None) -> bool:
    """Tell whether a user gave a name, if it is there."""
    return name is not None and bool(name.text) and name.origin.type == "user"


def keys_given(names: Texts) -> set[str]:
    """Return the keys of those names."""
    return {name_key(name) for name in names_given(names)}


def with_name_typed(names: Texts, chosen: str) -> Names:
    """Return the names of an artist whom a user typed for a work, with one that is the
    user's. When none is, that is from before Artwall kept it, and before an artist had
    names in other languages: the one whose language is not known, or the English one."""
    if any(one.origin == USER for one in names.values()):
        return dict(names)
    before = (one for one in (NOT_KNOWN, ENGLISH) if one in names)
    typed = next(before, None) or language_shown(names, chosen)
    return {
        language: replace(one, origin=USER) if language == typed else one
        for language, one in names.items()
    }


def is_told_artist(names: set[str], told: ToldArtist) -> bool:
    """Tell whether an artist with names of these keys has one of those that a source
    tells, however it is written."""
    theirs = [*told.names.values(), *filter(None, [told.found_by])]
    if names & {name_key(name) for name in theirs}:
        return True
    written = {written_out(name) for name in theirs} - {()}
    return any(written_out(name) in written for name in names)


def typed_apart(ours: Texts, theirs: Texts) -> bool:
    """Tell whether a user typed different names for two artists in one language. A name
    whose language is not known can be in any."""
    return any(
        name_key(one.text) != name_key(other.text)
        for language, one in ours.items()
        for other_language, other in theirs.items()
        if one.origin.type == other.origin.type == "user"
        and (language == other_language or NOT_KNOWN in (language, other_language))
    )


def with_names_told(
    names: Texts, told: ToldArtist, chosen: str, *, gave_the_artist: bool
) -> Names:
    """Return the names of an artist with those of a source in the languages without one,
    or where only the Curator made one.

    Unless the source gave the work its artist, the name that shows goes on to show."""
    keys = {name_key(name) for name in told.names.values()}

    def in_wrong_language(language: str, one: Text) -> bool:
        """This source gave it before anybody told its language."""
        key = name_key(one.text)
        told_here = name_key(told.names.get(language, ""))
        return one.origin == told.origin and key in keys and key != told_here

    kept = {
        language: one
        for language, one in names.items()
        if not in_wrong_language(language, one)
    }
    for language, name in told.names.items():
        there = kept.get(language)
        if language == NOT_KNOWN and name_key(name) in keys_given(kept):
            continue
        if there is None or there.origin.type == "curator":
            kept = with_text(kept, language, Text(name, told.origin))
    typed = names.get(NOT_KNOWN)
    if typed is not None and is_users(typed) and ENGLISH not in given_by_others(names):
        # It showed in English, where that of the source would go before it now.
        kept = with_text(kept, ENGLISH, typed)
    return _still_showing(names, kept, chosen, is_replaced=gave_the_artist)


def names_of_one(ours: Texts, theirs: Texts, chosen: str) -> Names:
    """Return the names of two artists who are one. In a language in which both have a
    name, that of a user stays, and then ours."""
    both = united(ours, theirs)
    shown = theirs.get(NOT_KNOWN)
    if shown is not None and shown.origin.type == "user":
        both = _still_showing(theirs, both, chosen, is_replaced=True)
    return _still_showing(ours, both, chosen, is_replaced=True)


def with_name_translated(names: Texts, language: str, name: str) -> Names:
    """Return the names of an artist with what the Curator calls them in a language,
    unless somebody else gave a name in it. The very name that they have, of which
    nobody told the language, turns out to be in this one.

    A name that a user typed before Artwall kept languages is in any, for all that
    anybody knows, so nothing takes its place."""
    given = given_by_others(names)
    if language in given:
        return dict(names)
    unknown = given.get(NOT_KNOWN)
    if unknown is not None and name_key(unknown.text) == name_key(name):
        rest = {one: text for one, text in names.items() if one != language}
        return with_language_told(rest, language)
    if is_users(unknown):
        return dict(names)
    names = _told_in_english(names, language)
    given = given_by_others(names)
    original = language_shown(given, language)
    is_kept = original is not None and name_key(given[original].text) == name_key(name)
    translated = Text(name, CURATOR, made_from=original, kept=is_kept)
    return with_text(names, language, translated)


def renamed(names: Texts, language: str, name: str) -> Names:
    """Return the names of an artist whom a user calls so in a language, for all of their
    works. Those in the other languages stay.

    A name whose language is not known counts as the English one where English showed it
    and the user gives one in another language, or English would show that one now."""
    return with_text(_told_in_english(names, language), language, Text(name, USER))


def _told_in_english(names: Texts, language: str) -> Texts:
    """Return the names with the one that English shows as the English one, before an
    artist gets a name in another language that would show in its place."""
    if language != ENGLISH and language_shown(names, ENGLISH) == NOT_KNOWN:
        return with_language_told(names, ENGLISH)
    return names


def names_after_yes(ours: Texts, theirs: Texts, language: str) -> Names:
    """Return the names of two artists of whom a user said, in a form in this language,
    that they are one. Our name in it goes on to show, whoever gave the other one,
    because that is what the user was told. The others are as in names_of_one, where a
    name whose language is not known counts as in renamed. That of the other artist does
    so only when we have no English one, which would show in its place anyway."""
    ours = _told_in_english(ours, language)
    if ENGLISH not in ours:
        theirs = _told_in_english(theirs, language)
    both = names_of_one(ours, theirs, language)
    shown = text_to_show(ours, language)
    if text_to_show(both, language) == shown:
        return both
    return with_text(both, language, ours.get(language) or Text(shown, USER))


def _still_showing(
    before: Texts, after: Names, chosen: str, *, is_replaced: bool
) -> Names:
    """Return the names with the one that showed before in the chosen language, when that
    was in a language that is not known and others go before it now. That is for what a
    user typed, for another way to write the same name, and for a name that nothing
    replaced."""
    if language_shown(before, chosen) != NOT_KNOWN:
        return after
    showed, shows = before[NOT_KNOWN], text_to_show(after, chosen)
    if showed.text == shows:
        return after
    there = after.get(chosen)
    if there is not None and there.origin.type == "user":
        return after
    is_same = written_out(showed.text) == written_out(shows)
    if is_same and is_shouted(showed.text) and not is_shouted(shows):
        return after
    if showed.origin.type == "user" or is_same or not is_replaced:
        return with_text(after, chosen, Text(showed.text, showed.origin))
    return after
