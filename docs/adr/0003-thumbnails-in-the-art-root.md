# Thumbnails in the art root, the catalog outside it

Scanning and editing details do not change or move the user's files in the art root. Artwall manages its own folder there, `.artwall-data`, which holds the thumbnails, and only the confirmed files of a work during an explicit delete, after a fresh art-root check. The catalog, the settings, and the keys stay in `DATA_DIR`. A user can explicitly delete a whole work from the app; Artwall then deletes that work's image files and matching sidecars and removes its catalog entry. Pictures already sent to Frame TVs are not deleted. See [ADR 0009](0009-delete-any-artwork-from-the-app.md).

Thumbnails are the only large data, up to 36GB, and Artwall can make them again. As a Home Assistant app, Artwall runs on a small disk while the art is on a network drive, so they belong with the art. An app has a private `/data` folder without any configuration, so the art root stays the only folder to choose.

## Considered options

- Everything in `DATA_DIR`: apart from explicit add and delete actions, the art root stays read-only, but thumbnails fill the disk of the Home Assistant server.
- Everything in the art root: favorites and edits move along with the art. But SQLite advises against databases on network drives, a drive that is not connected would look like a new installation, and a share may show the keys to others.

## Consequences

- Artwall never creates the art root itself, because an empty folder in place of a missing drive would look like an empty library.
- Without permission to write, thumbnails are made each time they are shown, and no art can be added or deleted.
- Art that users add through Artwall belongs in a visible folder of the art root, not in `.artwall-data`, which scans skip and users may remove.
- Art that a user adds is a new file with a name that was free. Artwall never writes to it again, except when the user explicitly deletes the work. Deleting a work does not remove its folder.
- The user chooses the folder, or has Artwall make one. Artwall removes a folder only when it just made it and could not save the picture in it.
- Artwall puts added art in the catalog itself, together with its details, and does not wait for a scan. The file gets its name last, so a save that fails leaves nothing behind. While the catalog has art and the art root has none, Artwall adds nothing, because the drive may not be connected.
