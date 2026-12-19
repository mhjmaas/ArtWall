# Artwall

Local-first personal artwork gallery context and vocabulary.

## Language

**Artwork ID**:
A full-file SHA-256 hash paired with the normalized relative path, keeping duplicate files distinct. The ID is regenerated from the current file identity, so content changes and renames or moves produce a new ID; catalog matching preserves metadata independently of ID changes.
_Avoid_: filename, path only

**Catalog freshness**:
The age of the last successfully committed catalog snapshot, rather than a guarantee that current artwork files are reflected.
_Avoid_: real-time catalog

**Artwork**:
An image file in the read-only art root, represented by a catalog entry.
_Avoid_: asset, media item

**Active result set**:
The artworks matching the current text query and active filter groups, in deterministic catalog order.
_Avoid_: current page

**Infinite artwork wall**:
A continuously loaded browsing surface for an active result set, rather than a fixed paginated grid.
_Avoid_: infinite feed

**Sidecar**:
A JSON metadata file associated with an artwork, optionally defining its title, artist, year, tags, and collections.
_Avoid_: metadata file

**Favorite**:
An artwork marked as a personal shortcut, distinct from a collection.
_Avoid_: bookmark, star

**Collection**:
A user-visible grouping of artworks. Artwall supports physical folders, sidecar-defined collections, and saved searches; collection identity includes its source and name, so same-named collections from different sources remain distinct.
_Avoid_: album, gallery

**Saved search**:
A named, reusable filter preset that produces a collection of artworks by evaluating its predicate live against the current catalog.
_Avoid_: bookmark, favorite
