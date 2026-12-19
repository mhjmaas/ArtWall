# Content-hash artwork identity

> **Status:** Partially superseded by specification #16. Every rescan now hashes every cataloged file; the hash-plus-normalized-path Artwork ID decision remains in force.

Artwork IDs combine a full-file SHA-256 hash with the normalized relative path. This preserves identity across renames and moves while keeping duplicate files as separate catalog entries. The original proposal to hash only new or changed files on later scans was superseded by specification #16; every rescan now hashes every cataloged file so content changes are detected even when size and modification time are unchanged.

## Considered options

- Path-only IDs: simpler, but lost identity on renames.
- Hash-only IDs: deduplicated identical files, but collapsed distinct catalog entries.
