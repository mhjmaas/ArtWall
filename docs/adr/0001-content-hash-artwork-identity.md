# Content-hash artwork identity

Artwork IDs combine a full-file SHA-256 hash with the normalized relative path. This preserves identity across renames and moves while keeping duplicate files as separate catalog entries; later scans hash only new or changed files to keep incremental scans practical.

## Considered options

- Path-only IDs: simpler, but lost identity on renames.
- Hash-only IDs: deduplicated identical files, but collapsed distinct catalog entries.
