"""Something that has a text in several languages: which one shows, and what becomes of
the others when one changes."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace

from artwall.artworks.origins import ARTWALL, FILE, USER, Origin
from artwall.languages.offered import ENGLISH, NOT_KNOWN
from artwall.languages.showing import language_to_show


@dataclass(frozen=True)
class Text:
    """A text in one language."""

    text: str
    origin: Origin
    made_from: str | None = None
    """The language of the text that this is a translation of."""
    outdated: bool = False
    """The text that it was made from changed since, or it is of an earlier match."""
    kept: bool = False
    """The Curator decided that the text it was made from is right in this language too,
    and did not translate it."""
    from_name: bool = False
    """It is a title that is only the name of a file, for want of a better one."""
    held_back: bool = False
    """The Curator may not hear of it, so nobody is asked to have it translated. That is
    for a text that names something hidden, until something else is hidden."""


Texts = Mapping[str, Text]
"""By the codes of their languages. An empty one was cleared in that language."""


def language_shown(texts: Texts, chosen: str) -> str | None:
    """Return the language of the text that shows, or None without any."""
    return language_to_show({one: text.text for one, text in texts.items()}, chosen)


def text_to_show(texts: Texts, chosen: str) -> str:
    """Return the text that shows, which is empty without any."""
    language = language_shown(texts, chosen)
    return "" if language is None else texts[language].text


def text_to_go_by(texts: Texts, chosen: str) -> str:
    """Return the text that says what is true now, for somebody who acts on it: the one
    that shows, or when that is outdated, the one that it was made from."""
    language = language_shown(texts, chosen)
    if language is None:
        return ""
    shown = texts[language]
    original = texts.get(shown.made_from or "")
    if shown.outdated and original is not None and original.text:
        return original.text
    return shown.text


def is_missing(texts: Texts, language: str) -> bool:
    """Tell whether something has a text, but none in this language, or only an outdated
    one. Where a user cleared it, it is not missing, and the name of a file is no text.
    Neither is an outdated one: nothing good can be made from it, or one that is held
    back. So what is only there
    in one language is never missing in it. One whose language is not known counts as
    English, which it nearly always was while Artwall was only in that. The catalog
    counts works by the same rule, in translating/lacking.py."""
    own = texts.get(language)
    if own is not None and not own.outdated:
        return False
    there = {one for one, text in texts.items() if can_be_translated(text)}
    return bool(there) and not (language == ENGLISH and NOT_KNOWN in there)


def can_be_translated(text: Text) -> bool:
    """Tell whether another text can be made from this one."""
    is_new = not text.outdated and not text.held_back
    return bool(text.text) and not text.from_name and is_new


def text_to_translate(texts: Texts, language: str) -> tuple[str, Text] | None:
    """Return the text from which the one that is missing in a language is made, with
    its own language: first one that a user typed, then the English one, then any
    other."""
    if not is_missing(texts, language):
        return None

    def order(one: str) -> tuple[bool | str, ...]:
        is_translated = texts[one].made_from is not None
        by_user = texts[one].origin.type == "user"
        return not by_user, one != ENGLISH, one == NOT_KNOWN, is_translated, one

    usable = [one for one, text in texts.items() if can_be_translated(text)]
    first = min(usable, key=order, default=None)
    return None if first is None else (first, texts[first])


def with_text(texts: Texts, language: str, text: Text) -> dict[str, Text]:
    """Return the texts with another one in a language."""
    changed = {**texts, language: text}
    return {
        one: text if one == language else _after(other, texts, changed)
        for one, other in changed.items()
    }


def with_language_told(texts: Texts, language: str) -> dict[str, Text]:
    """Return the texts once somebody told the language of the one for which that was
    not known, with what was made from it. When there is one in that language already,
    both stay as they are, unless the Curator made that of this very text."""
    there = texts.get(language)
    is_taken = there is not None and there.text and not _gives_way(there, NOT_KNOWN)
    if NOT_KNOWN not in texts or is_taken:
        return dict(texts)
    return _in_another(texts, NOT_KNOWN, language)


def _gives_way(text: Text, language: str) -> bool:
    """Tell whether a text is only what the Curator made of the one in a language, which
    turns out to be in the language of the translation."""
    return text.origin.type == "curator" and text.made_from == language


def in_languages_of_sidecars(
    texts: Texts, languages_of: Callable[[str], Sequence[str]]
) -> dict[str, Text]:
    """Return the texts with those from a file in the language that a sidecar tells of
    these words. Languages_of returns all that sidecars tell of some words, first the
    one that goes before the others.

    A text that has one of them stays there, so that two sidecars that disagree do not
    move it with every scan. So does one whose place somebody else's text has, or a user
    cleared. Only what the Curator made of this very text gives way."""
    told = dict(texts)
    for language, text in texts.items():
        languages = languages_of(text.text) if text.origin == FILE else ()
        if not languages or language in languages:
            continue
        there = told.get(languages[0])
        if there is not None and not _gives_way(there, language):
            continue
        told = _in_another(told, language, languages[0])
        # The sidecar says that it is a title, also when the file is called so.
        told[languages[0]] = replace(text, from_name=False)
    return told


def _in_another(texts: Texts, before: str, language: str) -> dict[str, Text]:
    """Return the texts with one in another language than before, with what was made
    from it."""
    return {
        language if one == before else one: replace(text, made_from=language)
        if text.made_from == before
        else text
        for one, text in texts.items()
        if one != language
    }


def with_shown(texts: Texts, chosen: str, language: str, text: Text) -> dict[str, Text]:
    """Return the texts with one that has to show from now on, whatever its language is.

    It takes the place of the text in the chosen language, and stands under its own
    language. When it would not show there, or replace what a user typed or emptied in
    another language, it stands under the chosen one. What a user typed there in the
    very same words stays theirs."""
    if language == chosen:
        return with_text(texts, chosen, text)
    there = texts.get(language)
    if there is not None and there.origin.type == "user":
        if there.text != text.text:
            return with_text(texts, chosen, text)
        text = there
    others = {
        one: _without_original(other, chosen)
        for one, other in texts.items()
        if one != chosen
    }
    changed = with_text(others, language, text)
    if language_shown(changed, chosen) != language:
        return with_text(texts, chosen, text)
    return changed


def _without_original(text: Text, language: str) -> Text:
    """Return a text after the one in a language is gone for another."""
    if text.made_from != language or text.origin.type == "user":
        return text
    return replace(text, outdated=True)


def _after(text: Text, before: Texts, now: Texts) -> Text:
    """Return a text after others changed: the one rule for what becomes outdated. That
    is a translation of which the original is another text now, and never what a user
    typed. One that was cleared says nothing else than its translation."""
    if text.made_from is None or text.origin.type == "user":
        return text
    original = now.get(text.made_from)
    if original is None or not original.text:
        return text
    earlier = before.get(text.made_from)
    changed = earlier is None or earlier.text != original.text
    return replace(text, outdated=text.outdated or changed)


def combined(ours: Texts, theirs: Texts, chosen: str) -> dict[str, Text]:
    """Return the texts of something that something else goes on as, which takes over
    only those in the languages that it lacks.

    A text whose language is not known says nothing about a language that is lacking, so
    that is only taken over when there is nothing else. What showed still shows: when
    another text would go before it, it becomes the one in the chosen language."""
    both = {
        **{
            language: text
            for language, text in theirs.items()
            if not (language == NOT_KNOWN and ours)
        },
        **ours,
    }
    showed = text_to_show(ours, chosen)
    if showed and text_to_show(both, chosen) != showed:
        both[chosen] = Text(showed, USER)
    return {
        language: text if language in ours else _after(text, theirs, both)
        for language, text in both.items()
    }


def with_typed_first(ours: Texts, theirs: Texts, chosen: str) -> dict[str, Text]:
    """Return ours with what a user typed among theirs in place of what Artwall brought,
    for something that is about to take over theirs.

    Artwall's translation of a text that gives way goes too, or it would show in the
    place of what the user typed. What a user typed among ours stays."""
    typed = {
        language: text
        for language, text in theirs.items()
        if text.text and text.origin == USER
    }
    shown = language_shown(ours, chosen)
    shows_artwalls = shown is not None and ours[shown].origin == ARTWALL
    if not shows_artwalls:
        typed = {
            language: text
            for language, text in typed.items()
            if language in ours and ours[language].origin == ARTWALL
        }
    # Nobody knows which one a text in an unknown language would have to replace.
    gone = {
        language
        for language, text in ours.items()
        if text.origin == ARTWALL and (language in typed or NOT_KNOWN in typed)
    }
    gone |= {
        language
        for language, text in ours.items()
        if text.origin == ARTWALL and text.made_from in gone
    }
    kept = {one: text for one, text in ours.items() if one not in gone}
    return {**typed, **kept}


def united(ours: Texts, theirs: Texts) -> dict[str, Text]:
    """Return the texts of two things that turned out to be one, in every language that
    either has. Where both have one, a user goes before a source or a file, and the
    Curator comes last; otherwise ours stays."""
    both = {**theirs, **ours}
    for language in ours.keys() & theirs.keys():
        both[language] = min(ours[language], theirs[language], key=_rank)
    return {
        language: _after(text, ours if text is ours.get(language) else theirs, both)
        for language, text in both.items()
    }


def _rank(text: Text) -> int:
    return {"user": 0, "curator": 2}.get(text.origin.type, 1)
