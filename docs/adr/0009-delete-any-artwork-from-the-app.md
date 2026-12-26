# Delete any artwork from the app

> **Status:** Accepted.

Artwall lets users add pictures, so a mistaken addition should not be impossible to undo. Every artwork, whether scanned or manually added, can be deleted from the app, subject to safety checks. Deleting a whole work removes all of its present places and matching sidecars, and removes its catalog entry and references. A present artwork with a missing place is refused until that place is available; a missing artwork itself can be removed for good. Before deleting, Artwall compares a fresh art-root scan with the confirmed places, so a newly found identical file requires another confirmation rather than silently expanding the deletion. Pictures already sent to Frame TVs are left untouched, and an identical file added after a completed deletion is treated as a new artwork.

## Considered options

- **Only manually added works:** this would need provenance tracking and would leave scanned works impossible to correct.
- **Catalog-only removal:** this would preserve files that could reappear on the next scan.
- **Per-place deletion:** this could be useful later, but the first delete action removes the whole artwork so identical files cannot leave a shared work behind.

## Consequences

- The art root is no longer read-only during an explicit delete. Confirmation, verified paths, fresh duplicate checks, and staged-content checks are required.
- A durable commit marker in the catalog makes crash recovery deterministic; an uncommitted journal is rolled back and a committed one is finished.
- A sidecar shared with another remaining image, including a missing image or a case variant on a case-insensitive filesystem, is preserved. Folders and Frame TV copies are not removed.
