"""Which artist of the user's art a match is by, when a source spells the name in
another way than the art has it.

Artwall takes over another way to write the same spelling itself, when it saves. Of
names that are only alike, the Curator tells whether they are of the same person.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Annotated

from fastapi.concurrency import run_in_threadpool
from pydantic import Field

from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import name_key
from artwall.catalog.artists import KnownArtist
from artwall.catalog.choices import Choices
from artwall.catalog.curation import why_it_stays
from artwall.curator.curating.matching.match import Match
from artwall.curator.workbench import Workbench

ANOTHER = "a different artist"
WHICH_ARTIST = (
    "The user's art has artists whose names are like “{name}”, which artists_like_it"
    " lists with their number of works. Save the details again with everything else the"
    " same. When one of them is the same person, only spelled in another way, give that"
    " name as artist_as, exactly as it is listed. When none is, such as a relative or"
    f" somebody else with a name like it, give “{ANOTHER}” as artist_as. Do so too when"
    " a name with only_in_file_names is misspelled, because nobody checked those."
)
ArtistAs = Annotated[
    str,
    Field(
        description="Only when Artwall asked which artist of the user's art it is: one"
        f" of the names that it listed, or “{ANOTHER}”.",
    ),
]


@dataclass(frozen=True)
class WhichArtist:
    """The artists in the user's art that can be the one of a match."""

    name: str = ""
    """The artist as the source spells it."""
    alike: Sequence[KnownArtist] = ()
    chosen: str | None = None
    """The one that the Curator chose, in the spelling of the art."""
    is_another: bool = False
    """The Curator said that it is none of them."""

    @property
    def is_open(self) -> bool:
        """Whether the Curator still has to tell which one it is."""
        return bool(self.alike) and not self.chosen and not self.is_another

    def question(self) -> dict[str, object]:
        """Return what to ask the Curator."""
        return {
            "problem": WHICH_ARTIST.format(name=self.name),
            "artists_like_it": [
                {
                    "name": one.name,
                    "works": one.works,
                    **({"only_in_file_names": True} if one.only_in_file_names else {}),
                }
                for one in self.alike
            ],
        }


async def which_artist(
    workbench: Workbench,
    stored: ArtworkRecord,
    match: Match | None,
    choices: Choices,
    given: str | None,
) -> WhichArtist:
    """Return which artist of the user's art a match is by, with what the Curator gave
    for it. Only a name that Artwall found counts, because the Curator gives none of its
    own. There is nothing to tell when the artist of the work stays as it is."""
    if (
        match is None
        or "artist" not in match.fields
        or why_it_stays(stored, "artist", choices, "curated") is not None
    ):
        return WhichArtist()
    name = str(match.fields["artist"][0])
    alike = await run_in_threadpool(
        lambda: workbench.library.catalog.curators_art.artists(stored.id).like(name)
    )
    # A model can add to it, such as the number of works.
    key = name_key(given or "")
    chosen = max(
        (one.name for one in alike if key.startswith(name_key(one.name))),
        key=len,
        default=None,
    )
    return WhichArtist(name, alike, chosen, key.startswith(ANOTHER))
