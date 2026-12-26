# Artwall

Artwall hangs your own art on an endless wall. Point it at a folder with paintings, photos, or pictures that you made, and everybody at home can browse it, search it, and send a favorite to a Samsung Frame TV.

It runs in your own home, in Home Assistant or in Docker, and needs no account.

![The start of the wall, with Artwall's logo painted on it, framed landscapes beside the name of their folder, and below them the search, the filters, and a map](docs/images/wall.jpg)

Artwall is free. If you enjoy it, you can support its development:

<p align="center">
  <a href="https://ko-fi.com/mhjmaas"><img src="docs/images/support/ko-fi.svg" height="44" alt="Support on Ko-fi"></a>
  <a href="https://paypal.me/mhjmaas"><img src="docs/images/support/paypal.svg" height="44" alt="Donate on PayPal"></a>
</p>

## What you get

- **A wall, not a file list.** Your art hangs framed, also with tens of thousands of works: folder by folder, or by artist, style, year, tag, or collection. A map takes you anywhere, and **Random work** surprises you.
- **Search and filters** by artist, style, year, tag, collection, and folder. Save a search, and it becomes a collection that keeps itself up to date.
- **Details for every work.** Look up a title, artist, year, and description in Wikidata, Wikipedia, and museum collections, or fill them in yourself. Artwall also reads the artist, title, and year from file names such as `Gustav Klimt - The Kiss (1908).jpg`.
- **A Curator that does it for you**, if you like. It uses a language model of your choice, also one that runs at home, to find out what your art is, and tells where it found each detail. For works that no museum has, such as sketches and prints, it can search the web, once you set that up.
- **Straight to your Frame.** Choose a mat, see how it looks, and send. It works with The Frame TVs from 2020 or later, and with more than one.
- **Your files stay under your control.** Artwall never changes or moves your art while scanning or editing details. You can explicitly delete a whole work from the app, including its files and matching sidecars.

[Using Artwall](docs/guide.md) shows all of it.

## Install

### Home Assistant

You need Home Assistant OS or Supervised.

1. Go to **Settings > Apps > Install app**, open the menu at the top right, choose **Repositories**, and add `https://github.com/mhjmaas/ArtWall`.
2. Install **Artwall**.
3. Bring your art to Home Assistant, in the way that suits you. The first three [tips](#tips) are easiest to follow before you do:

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

### Without any art yet

An empty art folder is fine. The first time that you open Artwall, it offers to [add your first picture](docs/guide.md#starting-without-any-art) from your computer, phone, or tablet.

## Tips

- **Name your files `Artist - Title (Year).jpg`**, if you can. When enough of them have such a name, Artwall [fills in those details](docs/guide.md#reading-file-names) without looking anything up, and the Curator has more to go on.
- **Give your folders clear names.** They are the headings on the wall, and the Curator takes them as a hint about the style.
- **Keep AI images, and pictures that are not art, in folders of their own.** You [mark each folder](docs/guide.md#marking-what-your-folders-hold) as Art, AI images, or Other, and the Curator only looks at art.
- **Let the Curator try a few works first.** The first-time setup offers it, so that you can see how well your model does before it goes through everything.
- **Say in a sentence what belongs in each style, tag, and collection.** The Curator [goes by that](docs/guide.md#styles-tags-and-collections) when it chooses them.

## Good to know

- **Your data** is in Artwall's data folder: your edits, favorites, settings, and keys. Back it up. In Home Assistant, it is part of the app's backup. In your art folder, Artwall adds the pictures you add and deletes only whole works you explicitly choose, plus a folder `.artwall-data` with small copies.
- **Updates** keep all of it. When a new version has to change how it is stored, Artwall saves a copy first.
- **What leaves your home:** when you or the Curator look something up, the search words go to the sources that you switched on. If you set up web search for the Curator, they also go to Tavily or to the search engines that your own SearXNG asks, and Artwall opens the websites that it finds. If you fill in a contact address, the sources that ask for one get it too. The Curator also sends details of your art to the model that you connect, and small copies of the pictures if you allow that. That stays at home when your model does.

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
