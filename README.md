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

For a production-style build, run:

```bash
pnpm run build
uv run --project backend python -m artwall
```

Open `http://127.0.0.1:8080`.

For development with live reload, run both servers in one command:

```bash
pnpm dev:full
```

Open the Vite URL it prints (usually `http://127.0.0.1:5173`). Uvicorn reloads the backend and Vite hot-reloads the frontend; Vite proxies API requests to port `8080`.

`ART_ROOT` is only read. SQLite and generated thumbnails are written below `DATA_DIR`; neither directory needs to be shared with Home Assistant. Real environment variables take precedence over `.env`.

The app scans on startup and when **Rescan art** is pressed. The wall requests 48 entries at a time and uses lazy thumbnails and placeholders.

## API

- `POST /api/rescan` scans and atomically replaces the catalog snapshot, returning scan status and a bounded first batch.
- `GET /api/art?limit=48&offset=0` returns a deterministic catalog page with `items`, `total`, `next_offset`, and `has_more`.
- `GET /api/art/{artwork_id}` returns one catalog entry. Artwork IDs contain the full source SHA-256 and normalized POSIX relative path.
- `GET /api/art/thumbnail?id=<artwork_id>` returns an on-demand WebP thumbnail.
- `GET /api/art/original?id=<artwork_id>` returns the original bytes without modifying them.
- `GET /api/health` is a lightweight launch check.

## Tests

```bash
pnpm install --frozen-lockfile
pnpm run build
uv run --project backend pytest backend/tests/test_api.py
uv run --project backend pytest backend/tests/test_browser.py
uv run --project backend pytest backend/tests
```

Use `pnpm run typecheck` to check the TypeScript frontend without building it.

The browser test starts the real standalone server with a fixture art root and a temporary private data directory, then drives the wall in Chromium. If Chromium is not installed, run `uv run --project backend playwright install chromium` first.
