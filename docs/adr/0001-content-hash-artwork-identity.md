# Content-hash artwork identity

> **Status:** Accepted. Ticket #69 took the path out of the Artwork ID, so that identical files are one artwork. Until then, the ID was the hash with the path, and every file was an artwork of its own.

An Artwork ID is the full-file SHA-256 hash: `sha256:<hash>`. Many people sort the same art more than once, by artist, by century, and by movement, and each copy then hung on the wall, was counted, and was curated by itself. Now identical files are one artwork that has several places. Moving, renaming, copying, or removing a file changes the places and not the ID. A user-requested deletion of the whole artwork is the exception: it removes every place and the catalog entry, and a later identical file is a new artwork.

An ID with a path, `sha256:<hash>:<path>`, is from before. Leaving out the path gives the present one, so old links work. A file that changed gives its artwork a new ID, and `former_ids` keeps the old one.

## Places

`artwork_files` has a row for every file, also for those that are missing. `artworks` has one row for each hash, with the path of the place where it hangs.

- **It hangs in the first of its present folders in the order of the wall**, whatever happened before. That needs no history, so a drive that returns restores the wall by itself. With a folder filter, it is the first place inside those folders.
- **Folders with different marks:** AI images wins over Other, and both win over Art. A missing copy keeps counting for its mark, because a picture must not become art, and go to a model, when a drive is not connected.
- **A copy whose content changes** becomes an artwork of its own that starts with the same details. When all copies change into different files, the one in the first folder keeps the artwork.
- **A gone copy was moved** when the same scan finds a new identical file. Otherwise it stays missing. Copies that are really gone are paired first, because a path that still has a file was more likely edited.
- **A move does not make a picture art.** When the old folder is marked AI images or Other, and that wins over the mark of the new one, the old place stays as a missing copy, so an AI image that turns up in an art folder is still an AI image. A scan cannot tell a move from a drive that was disconnected while a copy was added elsewhere, and a picture that was sent to a model cannot be taken back. So somebody who moves a picture on purpose has to choose its kind or remove the missing copy.
- **Adding art never makes a copy.** A picture that is already there as the very same file is not added again. When its work is missing, adding it brings the work back, with the same rules for its kind as when a scan finds it. But a person is there to ask, so where nobody marked the new folder, they say what the picture is, and that folder takes over no mark of an earlier one.
- **A missing copy belongs to the artwork with its content.** While all other copies have other content, it goes with the artwork that they became, and goes back once there is a file with its content again. So its mark keeps counting for the picture that it is about.

## Reusing stored hashes

Artwall also runs with its art on a network share, where hashing everything for one new picture reads the whole library over the network. So startup and automatic scans reuse the stored hash and picture facts of a file whose path, size, and modification time are unchanged. **Rescan art** hashes every file.

- **What this gives up:** an automatic scan misses a change that keeps both size and modification time, and damage to a file. Until the next **Rescan art**, the catalog and a stored thumbnail show the earlier content.
- **Files changed less than an hour before the last scan was published are hashed again**, because a file server may keep times in coarse steps or have a clock that is off. A file that was written to twice within one step would otherwise keep the first hash.
- **Files that the watcher reported are hashed again**, whatever their size and time.
- **Thumbnails follow the same rule**, but are only stored under the hash of the bytes that they were rendered from.

Network shares report no changes that other computers make, so a periodic check compares path, size, and modification time with the catalog and asks for a scan when something differs.

## Missing artwork

Ticket #61 has the catalog keep an artwork whose file is gone, until the file returns or a user removes it. A missing artwork can also be deleted individually for good. Every artwork, whether scanned or manually added, can be deleted; deletion is not limited to works added through the app. A present artwork with a missing place is refused until that place is available. See [ADR 0009](0009-delete-any-artwork-from-the-app.md).

- **It is in a table of its own**, `missing_artworks`, with the columns of `artworks`. A mark on the artworks themselves would need a condition in every query of the wall, the filters, the options, the Curator, and the thumbnails, and one that is forgotten shows art that is not there.
- **It only returns for the same content**, at any path, unlike an artwork that is there, which keeps its details when its only file changes.
- **An Artwork ID is either there or missing**, never both. An artwork with one file left is there, and its gone files are missing copies, which only `artwork_files` tells.
- **A scan that finds no art at all still fails**, as before. Otherwise a drive that is not connected would leave an empty wall. The exception is the first-time setup, until the user is past the folders. A user who takes the art out again there expects to start from nothing, the step with the folders says to check the drive, and the works are only missing, so they return with everything.

## Considered options

- Path-only IDs: simpler, but they lose the identity on renames.
- The hash with the path: every copy has details of its own, but nobody asked for that. It hung, counted, and curated the same picture more than once.
- Hiding copies on the wall only: the Curator, the counts, and the details would still differ for each file.
