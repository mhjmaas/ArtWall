# Developing Artwall

The backend is Python with FastAPI and SQLite, and the frontend is TypeScript with React and Tailwind CSS, built with Vite. [`AGENTS.md`](../AGENTS.md) lists what is in each folder, and [`CODING_STANDARDS.md`](../CODING_STANDARDS.md) tells how the code is written. [How Artwall works](how-it-works.md), the [API](api.md), and the [decision records](adr/) tell the rest.

## Set up

You need Node, [pnpm](https://pnpm.io), and [uv](https://docs.astral.sh/uv/).

```bash
cp .env.example .env
```

Set `ART_ROOT` and `DATA_DIR` in `.env` to folders on your computer, and install:

```bash
pnpm install --frozen-lockfile
```

```bash
uv sync --project backend --extra test
```

## Run

```bash
pnpm dev:full
```

This runs both servers with live reload. Open the address that Vite prints, usually `http://127.0.0.1:5173`. `pnpm start` builds the frontend and runs only the server, at `http://127.0.0.1:8080`.

## Settings

These are environment variables, or lines in `.env`. A real environment variable wins.

| Name | What |
| --- | --- |
| `ART_ROOT` | The folder with your art |
| `DATA_DIR` | The folder for the catalog, settings, and keys, on a local disk |
| `HOST`, `PORT` | Where Artwall listens: `127.0.0.1` and `8080`, or `0.0.0.0` in the image |
| `CURATOR_MODEL_ADDRESS`, `CURATOR_MODEL_NAME`, `CURATOR_MODEL_API_KEY` | Fill in the Curator's model until it is saved in Artwall. The address includes `/v1` |
| `INGRESS_GATEWAY`, `APP_OPTIONS` | Only for the Home Assistant app ([ADR 6](adr/0006-one-image-for-docker-and-home-assistant.md)) |
| `WIKIDATA_ADDRESS`, `COMMONS_ADDRESS`, `WIKIPEDIA_ADDRESS`, `WIKIART_ADDRESS`, `RIJKSMUSEUM_ADDRESS`, `TAVILY_ADDRESS` | Only for tests, which run these sites on their own computer |

A catalog from before the first release may be refused after an update. Move `DATA_DIR` away then, to scan your art into a new one. To test with an empty catalog, use **Start over** in Settings.

## Test

```bash
uv sync --project e2e
```

```bash
uv run --project e2e playwright install chromium
```

```bash
pnpm test
```

That runs the backend tests and then, if they pass, the browser tests. Each suite has its own command too:

```bash
pnpm run test:backend
```

```bash
pnpm run test:e2e
```

```bash
pnpm run typecheck
```

`backend/tests/` has the unit and API tests. `e2e/` has the browser tests, which run the built frontend against a real server. Both use several cores, so run one suite at a time. To run only some tests, give pytest their folder or file, and add `-n0` to run them one at a time:

```bash
uv run --project backend pytest backend/tests/lookup
```

```bash
uv run --project e2e pytest e2e/detail/test_favorites.py
```

## Walk through every screen

One of the browser tests opens every screen in English and in each other language, with the same art, 390 and 1440 pixels wide. It finds English that was left behind, words that are cut off where the English is not, and buttons with more lines than in English. It takes about half a minute by itself:

```bash
node scripts/build-frontend-if-changed.mjs
```

```bash
uv run --project e2e pytest e2e/walk
```

It tells all that it found at once, by the name of the screen, and keeps going when a screen cannot be reached. `e2e/walk/pictures/` has a picture of each, such as `wall/menu-390-nl.jpg` beside `wall/menu-390-en.jpg`. Look through them after changing words or a layout, because a word can fit and still read badly.

**A new screen goes in the walk**, also a new message for what goes wrong. The screens are in `e2e/walk/screens/`, by the place where they are: an Artwall with some art, which its screens share. Write how to get there, in English, and end by waiting for what the screen is about:

```python
@WALL.screen
def nothing_matches(visit: Visit) -> None:
    visit.page.goto("/?q=nowhere", wait_until="domcontentloaded")
    visit.page.get_by_role("button", name="Clear search and filters").wait_for()
```

- **The page is a new one each time**, and speaks English. The walk switches the language while the screen is open, so what the page does not say anew is found too.
- **`@WALL.screen_on_a_phone`** is for what only a phone has, and for what closes when the window gets another width.
- **`visit.hold("**/send")`** never answers a request, for a screen that waits. Of any other request that gets no answer the walk complains.
- **`visit.again`** is what brings the screen back after the switch. It is only for a screen that is another one when it is opened in the language, such as a form, which keeps the language that it was opened in.
- **Elements are found by helpers in `e2e/pages/`**, as in every browser test.
- **What a screen changes in Artwall stays for the screens after it** in the same place. `visit.stage` has the art root, the museum, the model, and the TVs around it.
- **A screen that needs another Artwall** gets a place of its own, `Place("name", …)`, which is added to `every_place.py`. Places run at the same time, so a place with more than about 30 screens is better split.
- **Names** of works, folders, lists, sources, and Frames are left alone, because the walk asks Artwall for them. Others that are only on the screen go in the `names` of the place. A word that the other language has as well goes in `same_words.py`, with the reason.

**What it does not find**, so look at the pictures:

- A sentence of which only a part is English.
- Words that are not cut off but squeezed, such as beside a long button.
- Words that are cut off in English too, and what goes on beyond the edge of a row that scrolls in English too. Only the open tab has to be in view there.
- Whether names of works, artists, and lists fit, because they hang elsewhere in each language.
- A screen that nobody added.

A new language is walked through as soon as it is offered.

## Read a translation

`pnpm run translations nl` makes a spreadsheet with every text in English and in Dutch, for somebody who reads them. [Adding a language](languages/README.md#reading-it-in-a-spreadsheet) tells what to do with the answers.

## Try the Curator out

This curates about 100 varied works with your own model without changing the catalog, and writes a report to `DATA_DIR/curator_trials/`. There you mark what it got right:

```bash
uv run --project backend python -m artwall.curator.curating.trying --works 100
```

`--ways` compares ways of working: `at-once`, with several steps at once, and `step-by-step`. Without it, the report has both.

`--language nl` has the Curator work as if Artwall were in that language, without switching it. Without it, that is the language of Artwall. Every trial reads a copy of the catalog, in a folder `catalog-copy-…` in `DATA_DIR/curator_trials/`. It is made anew after each change of yours, so what you mark as no art meanwhile goes to no model from then on. The copy goes away with the trial. When the trial was killed, the next one removes it, or Artwall when it starts. As any lookup does, a trial keeps the answers of sources in `DATA_DIR/source-answers`. The same `--seed` chooses the same works in each language.

The report has two marks for each work: one for its match and details, and one for the language, because a right match can come with a bad text. For the title, the artist, and the description it tells who gave them: a source, the file, you, or the Curator, who translated, kept, or wrote them. It also counts the texts that Artwall asked for again because they came in another language, and those that still did.

## Build

`pnpm run package` builds the Python packages into `backend/dist/`. This builds the image and tests it as Docker and as Home Assistant run it:

```bash
docker build -t artwall:try .
```

```bash
ARTWALL_IMAGE=artwall:try uv run --project e2e pytest e2e/image
```

To try the app in Home Assistant before a release, copy this repository to its folder for local apps, with what is in `home_assistant/` moved to the root, beside the `Dockerfile`. Remove the `image` line from `config.yaml`, so that Home Assistant builds the image itself.

## Release

GitHub Actions tries the image for each pull request, and publishes it for a release. [Releasing a new version](agents/releasing.md) tells the steps.
