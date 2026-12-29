"""HTTP routes for saved searches."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field, field_validator

from artwall.artworks.record import ArtworkKind, StatusFilter
from artwall.catalog.filters.collections import (
    InvalidCollectionFilter,
    parse_collection_filters,
)
from artwall.catalog.saved_searches import (
    DuplicateSavedSearchError,
    SavedSearch,
    SavedSearchNotFoundError,
    SavedSearchStore,
)
from artwall.core.addresses import Addressed
from artwall.core.codes import refused, told
from artwall.core.form_input import problem, refused_field


class SavedSearchInput(BaseModel):
    """Validated public representation of a saved-search predicate."""

    name: str = Field(min_length=1)
    query: str = ""
    folders: list[str] = Field(default_factory=list)
    collections: list[str] = Field(default_factory=list)
    artists: list[str] = Field(default_factory=list)
    years: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    styles: list[str] = Field(default_factory=list)
    kinds: list[ArtworkKind] = Field(default_factory=list)
    statuses: list[StatusFilter] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        """Normalize and validate the public saved-search name."""
        name = value.strip()
        if not name:
            raise problem(told("saved-search-name-missing"))
        return name

    @field_validator("collections")
    @classmethod
    def validate_collections(cls, values: list[str]) -> list[str]:
        """Validate source-qualified sidecar collection references."""
        try:
            parse_collection_filters(values, frozenset({"sidecar"}))
        except InvalidCollectionFilter as error:
            raise problem(told("collections-not-accepted")) from error
        return values


def saved_search_record(search: SavedSearchInput) -> SavedSearch:
    """Convert validated input to the saved-search storage record."""
    return SavedSearch(
        name=search.name,
        query=search.query,
        folders=search.folders,
        collections=search.collections,
        artists=search.artists,
        years=search.years,
        tags=search.tags,
        styles=search.styles,
        kinds=search.kinds,
        statuses=search.statuses,
    )


def create_saved_search_router(saved_searches: SavedSearchStore) -> APIRouter:
    """Build the routes that list, create, replace, and delete saved searches."""
    router = APIRouter()

    @router.get("/api/saved-searches")
    def list_saved_searches() -> dict[str, list[SavedSearch]]:
        """List all saved-search predicates."""
        return {"items": saved_searches.list()}

    @router.post("/api/saved-searches", status_code=201)
    def create_saved_search(search: SavedSearchInput) -> SavedSearch:
        """Create a named saved-search predicate."""
        try:
            return saved_searches.create(saved_search_record(search))
        except DuplicateSavedSearchError as error:
            raise refused(409, "saved-search-exists", name=search.name) from error

    @router.put("/api/saved-searches/{name:path}")
    def update_saved_search(name: Addressed, search: SavedSearchInput) -> SavedSearch:
        """Replace an existing saved-search predicate."""
        if search.name != name:
            raise refused_field("name", told("not-accepted"))
        try:
            return saved_searches.update(name, saved_search_record(search))
        except SavedSearchNotFoundError as error:
            raise refused(404, "saved-search-not-found", name=name) from error

    @router.delete("/api/saved-searches/{name:path}", status_code=204)
    def delete_saved_search(name: Addressed) -> None:
        """Delete a saved-search predicate by its full name."""
        try:
            saved_searches.delete(name)
        except SavedSearchNotFoundError as error:
            raise refused(404, "saved-search-not-found", name=name) from error

    return router
