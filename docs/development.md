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

## Read a translation

`pnpm run translations nl` makes a spreadsheet with every text in English and in Dutch, for somebody who reads them. [Adding a language](languages/README.md#reading-it-in-a-spreadsheet) tells what to do with the answers.

## Try the Curator out

This curates about 100 varied works with your own model without changing the catalog, and writes a report to `DATA_DIR/curator_trials/`. There you mark what it got right:

```bash
uv run --project backend python -m artwall.curator.curating.trying --works 100
```

`--ways` compares ways of working: `at-once`, with several steps at once, and `step-by-step`. Without it, the report has both.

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
