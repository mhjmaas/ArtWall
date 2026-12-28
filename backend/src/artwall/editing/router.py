"""The HTTP routes of the edit form: saving what a user changed about an artwork, and
the artists to choose from while typing one."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, Body, Query

from artwall.artworks.record import ArtworkRecord
from artwall.catalog.lists.artists.same_artist import SameArtistChangedError
from artwall.catalog.saving.edit import MAX_LENGTHS
from artwall.catalog.store import Catalog
from artwall.core.addresses import Addressed
from artwall.core.codes import refused
from artwall.editing.details import checked_details, same_artist_changed
from artwall.editing.schemas import SameArtistOut, SameArtistQuestionOut
from artwall.languages.asked import AskedLanguage
from artwall.lookup.results.recent import RecentResults


def create_edit_router(
    catalog: Catalog,
    serialize: Callable[[ArtworkRecord], dict[str, Any]],
    on_saved: Callable[[], None],
    recent: RecentResults,
) -> APIRouter:
    """Build the routes of the edit form, with the app's artwork serializer."""
    router = APIRouter()

    @router.get("/api/artists/like")
    def artists_like(
        q: Annotated[str, Query(max_length=MAX_LENGTHS["artist"])],
    ) -> dict[str, list[str]]:
        """List the artists whose names are like what was typed, but without its
        words, the most alike first."""
        return {"artists": catalog.typed_artists.like(q)}

    @router.get("/api/artists/same")
    def same_artist(
        work: Annotated[str, Query(max_length=4096)],
        name: Annotated[str, Query(max_length=MAX_LENGTHS["artist"])],
        language: AskedLanguage | None = None,
    ) -> SameArtistOut:
        """Tell what to ask about a name that is typed for the artist of a work, in a
        form in this language: whether it is of the same artist."""
        question = catalog.typed_artists.same_as(work, name, language)
        return SameArtistOut(question=question and SameArtistQuestionOut.of(question))

    @router.patch("/api/art/{artwork_id:path}")
    def save_details(
        artwork_id: Addressed, payload: Annotated[dict[str, Any], Body()]
    ) -> dict[str, Any]:
        """Save the given details, also by an Artwork ID from before its file changed.
        When that made two artists one, the answer has their names."""
        stored = catalog.find(artwork_id)
        if stored is None:
            raise refused(404, "artwork-not-found")
        edit = checked_details(catalog, recent, payload, stored=stored)
        if not edit.changes:
            raise refused(422, "nothing-to-save")
        try:
            saved = catalog.save_edit(stored.id, edit)
        except SameArtistChangedError as error:
            raise same_artist_changed() from error
        if saved is None:
            raise refused(404, "artwork-not-found")
        on_saved()
        answer = serialize(saved.record)
        if saved.one_artist_now:
            # For who saved it alone, so it is no part of the artwork.
            answer["one_artist_now"] = list(saved.one_artist_now)
        return answer

    return router
