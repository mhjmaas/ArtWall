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

The backend's packages in `backend/src/artwall/`, from top to bottom. A package imports only packages below it, and packages on one row do not import each other. The import-linter contract in `backend/pyproject.toml` is the source of truth.

| Package | What it holds |
| --- | --- |
| `app.py` | `create_app`, which puts the packages together and includes their routers |
| `editing/` | Saving what a user changed about an artwork |
| `lookup/`, `wall/`, `saved_searches/`, `sending/`, `shell/` | The metadata sources and looking up an artwork in them; what the wall and an artwork's page ask for, and Favorites; the routes for saved searches; sending artwork to a Frame, and practice sends; the browser app's page at each of its addresses |
| `scanning/`, `thumbnails/` | When the art root is scanned and what is known about it; making and keeping thumbnails, and serving them and the originals |
| `catalog/` | The SQLite catalog: schema, records, snapshots, order, sections, the Active result set with its filters and options, saved searches, and what saving an edit changes |
| `art_root/` | Finding images in the art root, reading them and their sidecars, telling changed files, and watching it |
| `artworks/` | What an artwork is: its record, origins, styles, and how names and words are compared |
| `core/` | Settings, the database connection, background work, the status feed, logging, tidy text, and checking form input |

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

The frontend table is the plan for the move to the layout in `CODING_STANDARDS.md` (Structure). The move may still change which features there are, and the commit that moves the code updates the table to match.

## Coding standards

`CODING_STANDARDS.md` defines how first-party code is written. Follow it when writing or reviewing code.

## Version control

Do not commit or push changes without explicit approval from the user first.
