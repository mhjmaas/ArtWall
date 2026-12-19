# Content-hash artwork identity

> **Status:** Partially superseded by specification #16 and clarified by ticket #34. Every rescan now hashes every cataloged file; the hash-plus-normalized-path Artwork ID decision remains in force, with IDs changing when either component changes.

Artwork IDs combine the current full-file SHA-256 hash with the normalized relative path. This keeps duplicate files as separate catalog entries, but content changes and renames or moves produce a new Artwork ID. Metadata matching uses previous catalog records independently of public ID stability, so curated metadata can survive those ID changes. The original proposal to hash only new or changed files on later scans was superseded by specification #16; every rescan now hashes every cataloged file so content changes are detected even when size and modification time are unchanged.

## Considered options

- Path-only IDs: simpler, but lost identity on renames.
- Hash-only IDs: deduplicated identical files, but collapsed distinct catalog entries.
