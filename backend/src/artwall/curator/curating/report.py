"""The page that reports a trial of the Curator: for each work, what it found, and
for the owner to mark right or wrong, with a count for each way of working.

It is one file without anything from elsewhere, so that it opens anywhere. Every
text in it is escaped, because file names, source texts, and notes are untrusted.
"""

from __future__ import annotations

import base64
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from html import escape
from pathlib import PurePosixPath

from artwall.artworks.record import ArtworkRecord
from artwall.catalog.saving.curation import Curation
from artwall.core.codes import ToldCode
from artwall.curator.curating.report_marks import (
    COUNT_HEADINGS,
    COUNTS,
    SCRIPT,
    STYLE,
    marks_of,
)
from artwall.curator.curating.report_texts import GivenText
from artwall.curator.writing import called
from artwall.languages.offered import NOT_KNOWN
from artwall.languages.telling import written_in


@dataclass(frozen=True)
class Way:
    """A way of working: with several steps at once, or one at a time."""

    name: str
    at_once: bool


@dataclass(frozen=True)
class Tried:
    """What came of one work, which the catalog does not keep."""

    before: ArtworkRecord
    # As it would be; None when nothing would change.
    after: ArtworkRecord | None
    curation: Curation | None
    # In plain words, such as "Curated" or "Stopped after 40 requests to the model".
    result: str
    steps: tuple[str, ...]
    seconds: float
    picture: bytes | None
    found_picture: bytes | None
    given: Mapping[str, GivenText] = field(default_factory=dict)
    """Who gave the title, the artist's name, and the description that it would have."""
    written_again: int = 0
    """How many texts Artwall asked for again, because they came in another language."""
    in_another_language: int = 0
    """How many are still in another one."""


_FIELDS = (
    ("Title", "title"),
    ("Artist", "artist"),
    ("Year", "year"),
    ("Style", "style"),
    ("Description", "description"),
    ("Tags", "tags"),
    ("Collections", "collections"),
)
_STATUSES = {
    "curated": "Curated",
    "unable-to-match": "Unable to match",
    "checked-by-you": "Checked by you",
    "waiting": "Waiting",
    "not-curated": "Not curated",
}


def _text(value: object) -> str:
    if value is None or value == () or value == "":
        return "—"
    if isinstance(value, tuple):
        return escape(", ".join(map(str, value)))
    return escape(str(value))


def _codes(added: Sequence[ToldCode]) -> str:
    """Return codes as they are, because only the browser app has words for them."""
    return "<br>".join(
        escape(
            " ".join(
                [
                    one["code"],
                    *(f"{name}: {one['values'][name]}" for name in one["values"]),
                ]
            )
        )
        for one in added
    ) or _text(None)


def _picture(content: bytes | None, caption: str) -> str:
    if content is None:
        return f"<figure><figcaption>{caption}: none</figcaption></figure>"
    data = base64.b64encode(content).decode()
    return (
        f'<figure><img src="data:image/jpeg;base64,{data}" alt="">'
        f"<figcaption>{caption}</figcaption></figure>"
    )


def _link(curation: Curation | None) -> str:
    match = curation and curation.match
    if not match:
        return "—"
    name = escape(match.source)
    link = match.link or ""
    if not link.startswith(("https://", "http://")):
        return name
    return f'<a href="{escape(link)}" rel="noreferrer">{name}</a>'


def _in(language: str | None) -> str:
    """Return the attribute that tells the language of a text."""
    known = language and language != NOT_KNOWN
    return f' lang="{escape(language)}"' if known else ""


def _who(given: GivenText | None, language: str) -> str:
    """Tell who gave a text, and its language when that is another one."""
    if given is None:
        return ""
    if given.language in (language, NOT_KNOWN):
        return escape(given.who)
    return escape(f"{given.who}, in {called(given.language)}")


def _rows(tried: Tried, language: str) -> str:
    after = tried.after or tried.before
    rows = []
    for label, name in _FIELDS:
        old, new = getattr(tried.before, name), getattr(after, name)
        changed = ' class="changed"' if old != new else ""
        given = tried.given.get(name)
        rows.append(
            f"<tr{changed}><th>{label}</th><td>{_text(old)}</td>"
            f'<td class="new"{_in(given and given.language)}>{_text(new)}</td>'
            f"<td>{_who(given, language)}</td></tr>"
        )
    status = _STATUSES[after.curation_status]
    if after.match_not_confirmed:
        status += ". Match not confirmed"
    rows.append(
        f"<tr><th>Status</th><td>{_STATUSES[tried.before.curation_status]}</td>"
        f'<td class="new">{status}</td><td></td></tr>'
    )
    return "".join(rows)


def _work(tried: Tried, way: int, number: int, language: str) -> str:
    record = tried.before
    path = PurePosixPath(record.relative_path)
    steps = "".join(f"<li>{escape(step)}</li>" for step in tried.steps)
    notes = tried.curation.notes if tried.curation else ""
    added = tried.curation.artwalls_notes if tried.curation else ()
    return (
        '<section class="work">'
        f"<h3>{escape(path.name)} <small>{escape(str(path.parent))}</small></h3>"
        '<div class="pictures">'
        f"{_picture(tried.picture, 'Your picture')}"
        f"{_picture(tried.found_picture, 'The one it found')}</div>"
        f'<p class="result">{escape(tried.result)}'
        f" <small>{tried.seconds:.1f} seconds</small></p>"
        "<table><tr><th></th><th>Before</th><th>After</th>"
        "<th>Who gave it</th></tr>"
        f"{_rows(tried, language)}<tr><th>Source</th><td colspan=3>{_link(tried.curation)}"
        f"</td></tr><tr><th>Notes</th><td colspan=3"
        f"{_in(written_in(notes, language))}>{_text(notes)}</td></tr>"
        f"<tr><th>Artwall adds</th><td colspan=3>{_codes(added)}</td></tr>"
        "<tr><th>Texts in another language</th><td colspan=3>"
        f"{tried.written_again} had to be written again,"
        f" {tried.in_another_language} still came in another language</td></tr></table>"
        f"<details><summary>What it did</summary><ol>{steps}</ol></details>"
        f"{marks_of(way, number)}</section>"
    )


def _summary(number: int, way: Way, tried: Sequence[Tried]) -> str:
    def counted(result: str) -> int:
        return sum(one.result == result for one in tried)

    failed = len(tried) - counted("Curated") - counted("Unable to match")
    seconds = sum(one.seconds for one in tried) / len(tried) if tried else 0
    return (
        f'<tr data-way-summary="{number}"><th>{escape(way.name)}</th>'
        f"<td>{len(tried)}</td><td>{counted('Curated')}</td>"
        f"<td>{counted('Unable to match')}</td><td>{failed}</td>"
        f"<td>{seconds:.1f}</td>"
        f"<td>{sum(one.written_again for one in tried)}</td>"
        f"<td>{sum(one.in_another_language for one in tried)}</td>{COUNTS}</tr>"
    )


def report_page(
    sections: Sequence[tuple[Way, Sequence[Tried]]], made: datetime, language: str
) -> str:
    """Return the report as a complete page, of a trial in which the Curator wrote in
    this language."""
    wrote_in = escape(called(language))
    title = f"Curator trial, {made:%Y-%m-%d %H:%M}"
    summary = "".join(
        _summary(number, way, tried) for number, (way, tried) in enumerate(sections)
    )
    parts = "".join(
        f"<h2>{escape(way.name)}</h2>"
        + "".join(
            _work(one, number, index, language) for index, one in enumerate(tried)
        )
        for number, (way, tried) in enumerate(sections)
    )
    return (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{escape(title)}</title><style>{STYLE}</style></head><body>"
        f"<h1>{escape(title)}</h1>"
        f"<p>The Curator wrote in {wrote_in}. Nothing in your catalog changed.</p>"
        "<p>Give each work two marks. For the match and details, a match that is not the"
        " same work is wrong, and so is a work that it could have matched but did not."
        f" For the language, tell whether its {wrote_in} reads well, whatever the match"
        " is. The marks stay in this browser.</p>"
        '<div class="wide"><table><tr><th>Way</th><th>Works</th><th>Curated</th>'
        "<th>Unable to match</th><th>Stopped</th><th>Seconds a work</th>"
        "<th>Texts written again</th><th>Texts still in another language</th>"
        f"{COUNT_HEADINGS}</tr>{summary}</table></div>"
        f"{parts}<script>{SCRIPT}</script></body></html>"
    )
