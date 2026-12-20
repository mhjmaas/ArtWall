# Artwall

## Agent skills

### Issue tracker

GitHub Issues are tracked through the `gh` CLI. See `docs/agents/issue-tracker.md`.

Before closing a ticket, add a comment summarizing the completed work and verification.

### Triage labels

The repo uses the five canonical triage labels. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context layout: root `GLOSSARY.md` and `docs/adr/`. See `docs/agents/domain.md`.

### Visual design

Use the `impeccable` skill for frontend UI design, refinement, and review. Product context lives in `PRODUCT.md`; create `DESIGN.md` and `.impeccable/` artifacts when establishing or refining a visual surface.

### Reference integration

`reference/` contains `ha-framedeck`, a symlink to the sibling repository. This is the integration we should be able to send art to, and thus to the Frame TV.

## Layout

| Path | What | Language |
| --- | --- | --- |
| `backend/` | The server: scans the art root, keeps the catalog, serves the API and the built frontend. The package is in `src/artwall/` and its tests are in `tests/` | Python (FastAPI) |
| `frontend/` | The browser app: the wall, the filters, an artwork's detail page, editing, lookup, sources, and sending. Vite builds it into `backend/src/artwall/static/` | TypeScript (React) |
| `e2e/` | Browser tests that run the built frontend against a real server; a uv project of its own | Python (pytest, Playwright) |
| `docs/` | ADRs and agent docs | Markdown |
| `reference/` | `ha-framedeck`, linked from the sibling repository; not part of Artwall | — |

The backend's packages in `backend/src/artwall/`, from top to bottom (`backend/pyproject.toml`'s import contract is the source of truth):

| Package | What it holds |
| --- | --- |
| `app.py` | `create_app`, which puts the packages together and includes their routers |
| `artworks/` | The public form of an artwork, its pages, and editing and favoriting it |
| `lookup/` | Searching sources for an artwork's details, and what came back |
| `sending/` | Sending artwork to a Frame, and practice sends |
| `sources/` | The metadata sources: their settings, keys, and the client that asks them |
| `scanning/` | Scanning the art root, reading image metadata and sidecars, and watching for changes |
| `thumbnails/` | Making and keeping thumbnails |
| `saved_searches/` | The routes for saved searches. Their store stays with the catalog, whose filters read it |
| `catalog/` | The SQLite catalog of artworks: schema, records, snapshots, order, sections, and the filters and options over it |
| `core/` | Settings, the database connection, background work, the status feed, logging, and checking form input |

The frontend's folders in `frontend/src/`:

| Folder | What it holds |
| --- | --- |
| `app/` | The app shell, routing, browser history, and `index.css` |
| `features/wall/` | The infinite artwork wall, its ledge, map, menu, lights, and random work |
| `features/filters/` | The filter drawer, its options and matches, the search field, and the filter parameters |
| `features/saved-searches/` | Saving a search as a collection |
| `features/detail/` | An artwork's page: hanging, navigation, label, original, and favorite |
| `features/edit/` | The edit form, its fields, found values, and leaving with unsaved changes |
| `features/lookup/` | The lookup panel and its results |
| `features/sources/` | The metadata sources page |
| `features/sending/` | The send panel and mats |
| `components/`, `hooks/`, `lib/`, `styles/` | What more than one feature uses: shared components, hooks, the API client, and global CSS |

These tables are the plan for the move to the layout in `CODING_STANDARDS.md` (Structure). The move may still change which packages and features there are and in what order, and each commit that moves code updates the tables to match.

## Coding standards

`CODING_STANDARDS.md` defines how first-party code is written. Follow it when writing or reviewing code.

## Version control

Do not commit or push changes without explicit approval from the user first.
