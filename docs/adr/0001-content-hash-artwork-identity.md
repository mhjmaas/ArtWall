# Content-hash artwork identity

> **Status:** Partially superseded by specification #16 and clarified by ticket #34. Which scans hash every file is decided again under "Reusing stored hashes" below; the hash-plus-normalized-path Artwork ID decision remains in force, with IDs changing when either component changes.

Artwork IDs combine the current full-file SHA-256 hash with the normalized relative path. This keeps duplicate files as separate catalog entries, but content changes and renames or moves produce a new Artwork ID. Metadata matching uses previous catalog records independently of public ID stability, so curated metadata can survive those ID changes. The original proposal to hash only new or changed files on later scans was superseded by specification #16, which had every rescan hash every cataloged file, and is restored in part below.

## Reusing stored hashes

Artwall also runs with its art on a network share, where hashing everything for one new picture reads the whole library over the network. So startup and automatic scans reuse the stored hash and picture facts of a file whose path, size, and modification time are unchanged. **Rescan art** hashes every file.

- **What this gives up:** an automatic scan misses a change that keeps both size and modification time, and damage to a file. Until the next **Rescan art**, the catalog and a stored thumbnail show the earlier content.
- **Files changed less than an hour before the last scan was published are hashed again**, because a file server may keep times in coarse steps or have a clock that is off. A file that was written to twice within one step would otherwise keep the first hash.
- **Files that the watcher reported are hashed again**, whatever their size and time.
- **Thumbnails follow the same rule**, but are only stored under the hash of the bytes that they were rendered from.

Network shares report no changes that other computers make, so a periodic check compares path, size, and modification time with the catalog and asks for a scan when something differs.

## Considered options

- Path-only IDs: simpler, but lost identity on renames.
- Hash-only IDs: deduplicated identical files, but collapsed distinct catalog entries.
