# Artwall

Local-first personal artwork gallery context and vocabulary.

## Language

**Artwork ID**:
A full-file SHA-256 hash paired with the normalized relative path, keeping duplicate files distinct while preserving identity across renames.
_Avoid_: filename, path only

**Artwork**:
An image file in the read-only art root, represented by a catalog entry.
_Avoid_: asset, media item

**Sidecar**:
A JSON metadata file associated with an artwork, optionally defining its title, artist, year, tags, and collections.
_Avoid_: metadata file

**Favorite**:
An artwork marked as a personal shortcut, distinct from a collection.
_Avoid_: bookmark, star

**Collection**:
A user-visible grouping of artworks. Artwall supports physical folders, sidecar-defined collections, and saved searches.
_Avoid_: album, gallery

**Saved search**:
A named, reusable filter preset that produces a collection of artworks.
_Avoid_: bookmark, favorite
