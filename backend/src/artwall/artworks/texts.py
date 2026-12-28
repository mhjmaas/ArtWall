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
    """The text that it was made from changed since."""


Texts = Mapping[str, Text]
"""By the codes of their languages. An empty one was cleared in that language."""


def text_to_show(texts: Texts, chosen: str) -> str:
    """Return the text that shows, which is empty without any."""
    language = language_to_show({one: text.text for one, text in texts.items()}, chosen)
    return "" if language is None else texts[language].text


def with_text(texts: Texts, language: str, text: Text) -> dict[str, Text]:
    """Return the texts with another one in a language."""
    changed = {**texts, language: text}
    return {
        one: text if one == language else _after(other, texts, changed)
        for one, other in changed.items()
    }


def _after(text: Text, before: Texts, now: Texts) -> Text:
    """Return a text after others changed: the one rule for what becomes outdated. That
    is a translation of which the original is another text now, and never what a user
    typed."""
    if text.made_from is None or text.origin.type == "user":
        return text
    original = now.get(text.made_from)
    if original is None:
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
