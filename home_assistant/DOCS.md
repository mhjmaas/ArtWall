# Artwall

## Getting started

1. Bring your art to Home Assistant, in one of the three ways below.
2. On the **Configuration** tab, set **Art folder** to where it is, such as
   `/media/art`.
3. Start the app, and open **Artwall** in the sidebar.

| Your art | What to do |
| --- | --- |
| Up to a few hundred works | Copy it into the media folder |
| A large collection, or one on a computer or NAS | Share its folder |
| On a disk of the machine that runs Home Assistant | Add the disk |

Artwall does not change your art while scanning or editing details. It adds a folder
`.artwall-data` next to it, with small copies of the pictures, so that the wall opens fast.
Pictures that you add in Artwall are saved in your art folder too. You can explicitly delete
a whole work from the app, including its image files and matching sidecars.

If Artwall says that your art folder is not there, check the name on the
**Configuration** tab. Capitals count.

## Copy your art into the media folder

This is the easiest way, and your art is always there. It takes space on the disk of
Home Assistant, and makes backups with the media folder larger.

1. Go to **Settings > Apps > Install app**, and install **Samba share**.
2. On its **Configuration** tab, make up a username and a password, and save them. Then
   start it.
3. On your computer, open Home Assistant's folders, with the IP address of your Home
   Assistant in place of `192.168.1.10`:
   - **Windows:** type `\\192.168.1.10` in the address bar of File Explorer.
   - **Mac:** in Finder, choose **Go > Connect to Server**, and type
     `smb://192.168.1.10`.
4. Log in with that username and password, open `media`, and make a folder `art` in it.
5. Copy your art into it, and set **Art folder** to `/media/art`.

For a few pictures you need no other app. Once Artwall runs, choose **Add a picture**
there, one at a time. Or open **Media > My media** in Home Assistant, and choose
**Manage > Add media**. A file can be 20 MB at most, and you cannot make folders there.

## Share a folder of a computer or NAS

Your art stays where it is, and Home Assistant opens it over your network. The computer
or NAS has to be on when you use Artwall. If Home Assistant runs in a virtual machine,
this is also the way to use a folder of the computer that the virtual machine runs on.

### 1. Share the folder

- **Windows:** right-click the folder, and choose **Properties > Sharing > Share**. Add
  the user that Home Assistant will log in with, and let it read and write.
- **Mac:** go to **System Settings > General > Sharing**, switch on **File Sharing**, and
  open its settings with the button beside it. Add the folder. Then open **Options**,
  and switch on your user under **Windows File Sharing**, or Home Assistant cannot log
  in.
- **NAS:** make a shared folder with SMB, and a user that may read and write it.
- **Linux:** share it with Samba, or with NFS as below.

For NFS, install your system's NFS server, and add a line to `/etc/exports`. Use the
path of your folder, the IP address of your Home Assistant, and the user and group
numbers of the folder's owner, which `id` shows:

```text
/srv/art 192.168.1.10(rw,sync,no_subtree_check,all_squash,anonuid=1000,anongid=1000)
```

Then run `sudo exportfs -ra`.

### 2. Add it to Home Assistant

1. Go to **Settings > System > Storage**, and choose **Add storage**.
2. Fill in:

   | Field | With SMB | With NFS |
   | --- | --- | --- |
   | Name | `art`. Only letters, numbers, and underscores | The same |
   | Usage | **Media** | **Media** |
   | Type | **Samba/Windows (CIFS)** | **Network File System (NFS)** |
   | Server | The IP address of the computer or NAS | The same |
   | Remote share | The name of the share, without slashes | |
   | Remote share path | | The path from `/etc/exports`, such as `/srv/art` |
   | Username and password | Of the user that may open the share | |

3. Choose **Connect**.
4. Set **Art folder** to `/media/` followed by the name, such as `/media/art`, and
   restart Artwall. If your art is in a folder inside the share, add that too, such as
   `/media/art/Paintings`.

Give the computer or NAS a fixed IP address in your router, or Home Assistant loses it
when the address changes.

Let the share allow writing, so that Artwall can keep its small copies of the
pictures, and save the pictures that you add in it. Without it Artwall still works, but
it makes the small copies again each time, and you cannot add pictures.

New art on a share shows up on the wall after about five minutes.

## Add a disk

This is for a USB or internal disk of the machine that runs Home Assistant. It needs
Home Assistant 2026.11 or newer.

1. Connect the disk. Home Assistant can use the usual formats, such as exFAT, NTFS, and
   ext4, and never formats it.
2. Go to **Settings > System > Storage**, and choose **Add storage**.
3. Choose **Local disk** as its type and **Media** as its usage, choose the disk, and
   give it a name, such as `art`. Leave **Read-only** off, for the small copies and
   for the pictures that you add in Artwall.
4. Choose **Connect**.
5. Set **Art folder** to `/media/` followed by that name, such as `/media/art`, and
   restart Artwall.

If Home Assistant runs in a virtual machine, pass the disk on to the virtual machine
first.

## The Curator's model

The Curator needs a model that you connect in Artwall's Settings. When it runs on another
computer, use that computer's IP address, such as `http://192.168.1.20:8000/v1`.
`localhost` does not work, because in here it means the app itself.

## Backups

A backup of this app holds your catalog, your settings, and your keys. Artwall stops
for a moment while Home Assistant makes it, and starts again by itself. What the
museums answered is left out, because Artwall can ask them again.

Your art is not a part of it. Art in Home Assistant's own media folder is in a backup
that includes the media folder, together with the small copies in `.artwall-data`, and
can make it large. Art on a network share or a disk of its own is in neither, so back
it up yourself.

## The language

Artwall speaks English and Dutch. A new Artwall starts in the language that Home Assistant is
in, under **Settings > System > General**, or in that of your browser when Home Assistant is
in English. The first-time setup asks whether that is right, and you can change it later in
Artwall's Settings, under **Language**. It is for everybody who uses this Artwall, whatever
language they use Home Assistant in. Artwall needs no permission for this.

This page and the options of the app follow the language of Home Assistant instead.

## Start over

**Start over** in Artwall's Settings empties the catalog, and also your settings and keys
if you choose that. You do not have to install the app again. Make a backup first if you
may want to go back, because you cannot reach the copy that Artwall keeps from Home
Assistant.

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
