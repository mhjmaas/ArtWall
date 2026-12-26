# Thumbnails in the art root, the catalog outside it

Artwall never changes, moves, or deletes the user's files in the art root. It only adds to it, and manages only its own folder there, `.artwall-data`. That folder holds the thumbnails. The catalog, the settings, and the keys stay in `DATA_DIR`.

Thumbnails are the only large data, up to 36GB, and Artwall can make them again. As a Home Assistant app, Artwall runs on a small disk while the art is on a network drive, so they belong with the art. An app has a private `/data` folder without any configuration, so the art root stays the only folder to choose.

## Considered options

- Everything in `DATA_DIR`: the art root stays read-only, but thumbnails fill the disk of the Home Assistant server.
- Everything in the art root: favorites and edits move along with the art. But SQLite advises against databases on network drives, a drive that is not connected would look like a new installation, and a share may show the keys to others.

## Consequences

- Artwall never creates the art root itself, because an empty folder in place of a missing drive would look like an empty library.
- Without permission to write, thumbnails are made each time they are shown, and no art can be added.
- Art that users add through Artwall belongs in a visible folder of the art root, not in `.artwall-data`, which scans skip and users may remove.
- Art that a user adds is a new file with a name that was free. Artwall never writes to it again.
- The user chooses the folder, or has Artwall make one. Artwall removes a folder only when it just made it and could not save the picture in it.
- Artwall puts added art in the catalog itself, together with its details, and does not wait for a scan. The file gets its name last, so a save that fails leaves nothing behind. While the catalog has art and the art root has none, Artwall adds nothing, because the drive may not be connected.
