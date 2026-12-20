# Artwall

Artwall is a standalone, local-first artwork gallery. This repository currently contains the first scan-to-wall slice: a recursive scanner, a SQLite catalog, a small FastAPI API, and a TypeScript/React wall styled with TailwindCSS and built with Vite.

## Run locally

Copy `.env.example` to `.env` and set your local paths:

```bash
cp .env.example .env
# Edit .env with your ART_ROOT and DATA_DIR
pnpm install --frozen-lockfile
uv sync --project backend --extra test
```

For a production-style startup, run:

```bash
pnpm start
```

This builds the frontend before starting the API server.

Open `http://127.0.0.1:8080`.

For development with live reload, run both servers in one command:

```bash
pnpm dev:full
```

The command builds the frontend once before starting both servers. Open the Vite URL it prints (usually `http://127.0.0.1:5173`), or `http://127.0.0.1:8080` for the built UI. Uvicorn reloads the backend and Vite hot-reloads the frontend; Vite proxies API requests to port `8080`.

`ART_ROOT` is only read. SQLite and generated thumbnails are written below `DATA_DIR`; neither directory needs to be shared with Home Assistant. Real environment variables take precedence over `.env`.

The app scans on startup, when **Rescan art** is pressed, and automatically when supported image files are added, modified, or deleted. Filesystem events are debounced and coalesced into background single-flight scans; there is no periodic refresh timer. The wall requests 48-entry natural-order keyset batches, prefetches near the scroll edge, virtualizes large loaded walls, and uses lazy thumbnails with a bounded in-memory LRU. It uses a vertical multi-column grid below 768px and horizontal scrolling rows above that breakpoint. Sidecar-only changes do not trigger automatic scans.

## API

- `POST /api/rescan` scans and atomically replaces the catalog snapshot, returning scan status and a bounded first batch.
- `GET /api/scan/status` reports queued, scanning, completed, and failed scan states, including the latest commit timestamp and trigger.
- `GET /api/scan/events` streams those status and commit events over SSE for the wall, with heartbeat and reconnect support.
- `GET /api/art?limit=48` returns the first deterministic natural-order keyset batch with `items`, `total`, `next_cursor`, and `has_more`. Pass `after=<next_cursor>` (or a raw Artwork ID) for the next batch. Legacy `offset` requests remain supported and include `next_offset`.
- `GET /api/art?favorite=true` returns only favorite artworks and composes with the existing text, folder, collection, and saved-search filters.
- `PUT /api/art/{artwork_id}/favorite` accepts `{"favorite": true}` or `{"favorite": false}` and persists that attribute in the catalog.
- `GET /api/saved-searches` lists named saved searches. `POST /api/saved-searches` creates one; `PUT` and `DELETE /api/saved-searches/{name}` update or remove it. Saved searches are stored in the catalog SQLite database.
- A saved search accepts `name`, `query`, `folders`, and `collections`. Its collections use the existing source-qualified `sidecar:name` form. Selecting it as `collection=saved-search:name` evaluates its predicate against the current catalog.
- `GET /api/art/{artwork_id}` returns one catalog entry. Artwork IDs contain the full source SHA-256 and normalized POSIX relative path.
- `GET /api/art/thumbnail?id=<artwork_id>` returns an on-demand WebP thumbnail.
- `GET /api/art/original?id=<artwork_id>` returns the original bytes without modifying them.
- `GET /api/health` is a lightweight launch check.

## Package

Build the frontend and Python distributions with:

```bash
pnpm run package
```

The Python distributions are written to `backend/dist/`.

## Tests

```bash
pnpm install --frozen-lockfile
uv sync --project backend --extra test
pnpm run test:backend
```

The test command builds the frontend first because the browser tests start the standalone server.

Use `pnpm run typecheck` to check the TypeScript frontend without building it.

The browser test starts the real standalone server with a fixture art root and a temporary private data directory, then drives the wall in Chromium. If Chromium is not installed, run `uv run --project backend playwright install chromium` first.
