# Artwall sends to Frame TVs itself

> **Status:** Accepted, for ticket #67. It replaces the order in `PLAN.md`, where sending through Home Assistant came first.

Artwall speaks to each Samsung The Frame over the local network. A user enters the TV's address, accepts Artwall with the remote, and sends. Nothing else has to be installed.

The code that talks to the TV is FrameDeck's, copied as it is into `backend/src/artwall/sending/samsung/` under its MIT license, with the commit that it came from. What Artwall does with it, such as connecting, waking, reusing, and tidying up, is in `sending/frames/`, so a later version of the copied code can take its place.

## Why

- With FrameDeck in between, a user needs Home Assistant, a second installation, and a folder that both can read, before the first picture hangs on the TV.
- FrameDeck's TV code needs no Home Assistant. A trial on a real Frame (QE50LS03FAUXXN, art API 6.0.0.0) on 2026-12-21 connected, sent, showed, put back, and deleted without it.
- It works the same on a computer and later as a Home Assistant App.

## Considered options

- Through FrameDeck: it handles most differences between TVs, and offers automations. It stays an optional extra that can run beside Artwall, because each connects to the TV under its own name.
- [`samsungtvws`](https://pypi.org/project/samsungtvws/): actively released, but under LGPL-3.0, and not tried.

## Consequences

- Samsung does not document this interface, and a firmware update can change it. That is now Artwall's to handle.
- A Frame counts as connected when its art connection works, because not every TV gives a token.
- A Frame is known by an ID of Artwall's own, with the TV's device ID beside it. The address and the name can both change, and nothing is sent to another TV that has the address now.
- The TV crops a picture of another shape when it has no mat. So Artwall sends the artwork on black in the shape of the screen then, and in its own shape with a mat.
- `DATA_DIR/frames.json` holds the Frames with their tokens and what was sent to them, readable for its user only. Only pictures in that record are ever deleted from a TV, and only when the TV lists them with the date that it gave them.
- The TV's certificate is self-signed, so it cannot be verified. Pictures only go to the address that the user entered.
