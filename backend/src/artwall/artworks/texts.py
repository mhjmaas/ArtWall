"""Something that has a text in several languages: which one shows, and what becomes of
the others when one changes."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace

from artwall.artworks.origins import USER, Origin
from artwall.languages.offered import NOT_KNOWN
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


Texts = Mapping[str, Text]
"""By the codes of their languages. An empty one was cleared in that language."""


def language_shown(texts: Texts, chosen: str) -> str | None:
    """Return the language of the text that shows, or None without any."""
    return language_to_show({one: text.text for one, text in texts.items()}, chosen)


def text_to_show(texts: Texts, chosen: str) -> str:
    """Return the text that shows, which is empty without any."""
    language = language_shown(texts, chosen)
    return "" if language is None else texts[language].text


def is_missing(texts: Texts, language: str) -> bool:
    """Tell whether something has a text, but none in this language, or only an outdated
    one. Where a user cleared it, it is not missing, and the name of a file is no text.
    Neither is an outdated one: nothing good can be made from it. So what is only there
    in one language is never missing in it. The catalog counts works by the same rule,
    in count_lacking."""
    own = texts.get(language)
    if own is not None and not own.outdated:
        return False
    return any(
        one.text and not one.from_name and not one.outdated for one in texts.values()
    )


def with_text(texts: Texts, language: str, text: Text) -> dict[str, Text]:
    """Return the texts with another one in a language."""
    changed = {**texts, language: text}
    return {
        one: text if one == language else _after(other, texts, changed)
        for one, other in changed.items()
    }


def with_language_told(texts: Texts, language: str) -> dict[str, Text]:
    """Return the texts once somebody told the language of the one for which that was not
    known, with what was made from it. When there is one in that language already, both
    stay as they are."""
    there = texts.get(language)
    if NOT_KNOWN not in texts or (there is not None and there.text):
        return dict(texts)
    return {
        language if one == NOT_KNOWN else one: replace(text, made_from=language)
        if text.made_from == NOT_KNOWN
        else text
        for one, text in texts.items()
        if one != language
    }


def with_shown(texts: Texts, chosen: str, language: str, text: Text) -> dict[str, Text]:
    """Return the texts with one that has to show from now on, whatever its language is.

    It takes the place of the text in the chosen language, and stands under its own
    language. When it would not show there, or replace what a user typed in another
    language, it stands under the chosen one."""
    if language == chosen:
        return with_text(texts, chosen, text)
    there = texts.get(language)
    if there and there.text and there.origin.type == "user":
        return with_text(texts, chosen, text)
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
