# Artwall

Artwall hangs your own art on an endless wall. Point it at a folder with paintings, photos, or pictures that you made, and everybody at home can browse it, search it, and send a favorite to a Samsung Frame TV.

It runs in your own home, in Home Assistant or in Docker, and needs no account.

![The wall, with framed landscapes hanging under the name of their folder, and below it the search, the filters, and a map](docs/images/wall.jpg)

## What you get

- **A wall, not a file list.** Your art hangs framed, folder by folder, also with tens of thousands of works. A map takes you anywhere, and **Random work** surprises you.
- **Search and filters** by artist, style, year, tag, collection, and folder. Save a search, and it becomes a collection that keeps itself up to date.
- **Details for every work.** Look up a title, artist, year, and description in Wikidata, Wikipedia, and museum collections, or fill them in yourself.
- **A Curator that does it for you**, if you like. It uses a language model of your choice, also one that runs at home, to find out what your art is, and tells where it found each detail.
- **Straight to your Frame.** Choose a mat, see how it looks, and send. It works with The Frame TVs from 2020 or later, and with more than one.
- **Your files stay as they are.** Artwall never changes, moves, or deletes your art.

[Using Artwall](docs/guide.md) shows all of it.

## Install

> [!WARNING]
> Artwall is new and not ready for everyday use yet. It still needs testing, so expect bugs, and keep a backup of its data. If something goes wrong, please [open an issue](https://github.com/mhjmaas/ArtWall/issues).

### Home Assistant

You need Home Assistant OS or Supervised.

1. Go to **Settings > Apps > Install app**, open the menu at the top right, choose **Repositories**, and add `https://github.com/mhjmaas/ArtWall`.
2. Install **Artwall**.
3. Bring your art to Home Assistant, in the way that suits you:

   | Your art | What to do | Space it takes in Home Assistant |
   | --- | --- | --- |
   | Up to a few hundred works | [Copy it into the media folder](home_assistant/DOCS.md#copy-your-art-into-the-media-folder). This is the easiest | All of it, and your backups grow too |
   | A large collection, or one on a computer or NAS | [Share its folder](home_assistant/DOCS.md#share-a-folder-of-a-computer-or-nas). That computer has to stay on | Almost none |
   | On a USB or internal disk of the machine that runs Home Assistant | [Add the disk](home_assistant/DOCS.md#add-a-disk) | Almost none |

4. Fill in where it is as **Art folder** on Artwall's **Configuration** tab, such as `/media/art`.
5. Start it, and open **Artwall** in the sidebar.

Everybody in the household can use it, behind Home Assistant's own login.

### Docker

1. Create a folder for Artwall's own data, on a local disk and not on a network share.
2. Copy [`compose.yaml`](compose.yaml), and fill in the paths of that folder and of your art.
3. Start it, and open `http://localhost:8080`:

```bash
docker compose up -d
```

> [!WARNING]
> In Docker, Artwall has no login. Anybody who reaches its port can see and change everything, so keep it on your home network, or behind a proxy with a login.

[Running in Docker](docs/guide.md#running-in-docker) has the other options.

## Good to know

- **Your data** is in Artwall's data folder: your edits, favorites, settings, and keys. Back it up. In Home Assistant, it is part of the app's backup. Next to your art, Artwall only adds a folder `.artwall-data` with small copies of the pictures.
- **Updates** keep all of it. When a new version has to change how it is stored, Artwall saves a copy first.
- **What leaves your home:** when you or the Curator look something up, the search words go to the sources that you switched on. If you set up web search for the Curator, they also go to Tavily or to the search engines that your own SearXNG asks, and Artwall opens the websites that it finds. The Curator also sends details of your art to the model that you connect, and small copies of the pictures if you allow that. That stays at home when your model does.

## Development

Artwall is made with Python and FastAPI, and with TypeScript and React.

```bash
cp .env.example .env
```

Fill in your folders in `.env`, and then:

```bash
pnpm install --frozen-lockfile
```

```bash
uv sync --project backend --extra test
```

```bash
pnpm dev:full
```

- [Developing Artwall](docs/development.md): settings, tests, and building the image
- [How Artwall works](docs/how-it-works.md): scanning, sources, the Curator, and where everything is kept
- [API](docs/api.md)
- [Decision records](docs/adr/) and [coding standards](CODING_STANDARDS.md)

Found a problem, or missing something? [Open an issue](https://github.com/mhjmaas/ArtWall/issues).

## Credits and license

Copyright © 2026 mhjmaas. Artwall has the [MIT license with the Commons Clause](LICENSE). You may use it, also in your business, and change and share it, as long as you do not sell it. That includes a changed version, and hosting or support that you charge for. The [license](LICENSE) has the exact terms.

The source code is open for everybody to read and change. Because selling is not allowed, it is not "open source" in the official sense.

Some parts have a license of their own:

- The code that talks to the TV comes from [FrameDeck](https://github.com/deedeetype/ha-framedeck) by Labwyze, under the [MIT license](backend/src/artwall/sending/samsung/LICENSE).
- The [Ysabeau](https://github.com/CatharsisFonts/Ysabeau) fonts have the [SIL Open Font License](frontend/public/ysabeau-OFL.txt).
- The paintings in the screenshot are in the public domain (CC0), from the Cleveland Museum of Art.

Artwall is an independent project. It is not affiliated with, endorsed by, or supported by Samsung, Home Assistant, or the museums and sites that it searches. Samsung and The Frame are trademarks of Samsung Electronics.
