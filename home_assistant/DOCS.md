# Artwall

## Getting started

1. Put your art in Home Assistant's media folder, for example in a folder `art`. You
   can also use a folder on another computer, as described below.
2. On the **Configuration** tab, set **Art folder** to where it is, such as
   `/media/art`.
3. Start the app, and open **Artwall** in the sidebar.

Artwall never changes your art. It only adds a folder `.artwall-data` next to it, with
small copies of the pictures, so that the wall opens fast.

If Artwall says that your art folder is not there, check the name on the
**Configuration** tab. Capitals count.

## Art on another computer or a NAS

An app cannot open every folder of the computer that Home Assistant runs on. Share the
folder instead, and add it to Home Assistant:

1. Share the folder on the computer or NAS where it is, with SMB (also called Windows
   sharing or Samba) or NFS. If Home Assistant runs in a virtual machine, share the
   folder on the computer that the virtual machine runs on.
2. In Home Assistant, go to **Settings > System > Storage** and choose **Add network
   storage**.
3. Give it a name, such as `art`, choose **Media** as its usage, and fill in the
   address and the name of the share.
4. Set **Art folder** to `/media/` followed by that name, such as `/media/art`, and
   restart the app.

Let the share allow writing, so that Artwall can keep its small copies of the
pictures. Without it Artwall still works, but it makes them again each time.

## The Curator's model

The Curator needs a model that you connect in Artwall setup. When it runs on another
computer, use that computer's IP address, such as `http://192.168.1.20:8000/v1`.
`localhost` does not work, because in here it means the app itself.

## Backups

A backup of this app holds your catalog, your settings, and your keys. Artwall stops
for a moment while Home Assistant makes it, and starts again by itself. What the
museums answered is left out, because Artwall can ask them again.

Your art is not a part of it. Art in Home Assistant's own media folder is in a backup
that includes the media folder, together with the small copies in `.artwall-data`, and
can make it large. Art on a network share is in neither, so back it up where it is.

## Updates

An update keeps your catalog and settings. When the catalog has to change for a new
version, Artwall first saves a copy of it. If that change fails, Artwall does not
start, your catalog is as it was, and the **Log** tab tells why and where the copy is.

You cannot go back to an older version with a newer catalog. Restore the backup that
Home Assistant made before the update instead.

## Artwall in its own browser tab

If you want to open Artwall without Home Assistant around it, switch on **Open Artwall
without Home Assistant** on the **Configuration** tab, and give the port a number under
**Network**, such as `8098`. **Artwall has no login there.** Anybody on your network can
see and change everything, so leave this off unless you need it.
