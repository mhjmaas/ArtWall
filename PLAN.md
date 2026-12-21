# Artwall

**Status:** Planning

Artwall is a local-first artwork gallery for browsing, searching, and exploring a personal collection of roughly 80,000 images, with optional delivery to a Samsung The Frame through the existing FrameDeck Home Assistant integration.

The intended workflow is:

1. Develop and test the gallery as a standalone application on a Mac.
2. Keep Home Assistant out of local development.
3. Add a small sending abstraction so the UI can be tested with a mock sender.
4. Later package the same application as a Home Assistant App and connect sending to FrameDeck.

Piper, Tailscale, MQTT, and other existing Home Assistant Apps are examples of the deployment ecosystem, not required dependencies for Artwall.

## Goals

- Provide a pleasant family-facing UI for browsing, searching, filtering, and exploring artwork.
- Handle an 80,000-item collection without creating 80,000 Home Assistant entities or loading the entire catalog into the browser.
- Keep original artwork files read-only.
- Run the gallery locally without Home Assistant.
- Introduce Home Assistant only when sending to FrameDeck is needed.
- Remain lightweight and flexible, with no external database server or cloud service required.
- Leave `ha-framedeck` unchanged; Artwall will consume FrameDeck rather than fork it.

## Non-goals for the first version

- No AI tagging, facial recognition, video processing, or cloud synchronization.
- No direct TV protocol implementation in the initial sender.
- No bulk upload of the collection to the Frame.
- No requirement to integrate with Piper, Tailscale, or MQTT.
- No modification of the original artwork files.

## Architecture

```text
Artwall application
├── Folder scanner
├── SQLite catalog + FTS5 search
├── Thumbnail generator and disk cache
├── React + TypeScript UI
└── Sender interface
    ├── MockSender           # local development
    ├── HomeAssistantSender  # later Home Assistant integration
    └── DirectFrameSender    # optional later experiment
```

The important separation is between the gallery and the sending boundary. Browsing and searching do not require Home Assistant. Sending can be mocked locally and connected to Home Assistant later.

## Stack

- **Backend:** Python with FastAPI.
- **Catalog/search:** SQLite with FTS5.
- **Images:** Pillow for metadata, orientation handling, and thumbnails.
- **Frontend:** TypeScript with React, styled with TailwindCSS, and built with Vite. pnpm manages frontend dependencies and builds.
- **Local server:** Uvicorn.
- **Later Home Assistant packaging:** Docker and the official Home Assistant App template.

SQLite and Pillow fit the existing FrameDeck repository's Python ecosystem, but Artwall will be a separate repository and will not depend on Home Assistant for its local gallery.

## Suggested repository layout

```text
.
├── backend/
│   ├── artwall/
│   │   ├── __init__.py
│   │   ├── __main__.py
│   │   ├── catalog.py
│   │   ├── config.py
│   │   ├── main.py
│   │   ├── scanner.py
│   │   ├── thumbnails.py
│   │   ├── sending/                 # Future sender boundary
│   │   │   ├── base.py              # Sender protocol and types
│   │   │   ├── mock.py              # Local MockSender
│   │   │   ├── home_assistant.py    # Future HA sender
│   │   │   └── direct_frame.py      # Optional experiment
│   │   └── static/                  # Generated Vite output
│   ├── tests/
│   │   ├── conftest.py
│   │   ├── test_api.py
│   │   ├── test_browser.py          # Full-stack browser test
│   │   ├── test_config.py
│   │   └── ...                      # Scanner, catalog, thumbnail,
│   │                                # sender, and performance tests
│   ├── pyproject.toml
│   └── uv.lock
├── frontend/
│   ├── src/
│   │   ├── App.tsx
│   │   ├── api.ts
│   │   ├── index.css
│   │   ├── main.tsx
│   │   └── components/              # Future gallery UI components
│   ├── tests/                       # Future React tests with mocked API
│   ├── index.html
│   ├── package.json
│   ├── tsconfig.json
│   └── vite.config.ts
├── ha-app/                          # Future HA App packaging
│   ├── Dockerfile
│   └── config.yaml
├── package.json                     # Root development/build scripts only
├── pnpm-workspace.yaml
├── pnpm-lock.yaml
├── .env.example
├── README.md
├── PRODUCT.md
├── DESIGN.md
├── GLOSSARY.md
├── AGENTS.md
├── docs/
└── reference/
```

The key future boundary is `backend/src/artwall/sending/`: the UI should depend on the sender interface, not on Home Assistant or TV-specific logic. Home Assistant credentials and TV pairing data must remain server-side and outside source control.

`backend/artwall/static/` remains generated output rather than hand-maintained frontend source.

## Implementation phases

### Phase 1: Standalone local skeleton

Create a Python virtual environment, build the React frontend with pnpm, and run the application locally:

```bash
python3 -m venv backend/.venv
source backend/.venv/bin/activate
uv sync --project backend --extra test
pnpm install --frozen-lockfile
pnpm run build

ART_ROOT=/path/to/your/art DATA_DIR="$HOME/.artwall" uv run --project backend python -m artwall
```

Open `http://127.0.0.1:8080`.

Initial configuration can use environment variables:

```text
ART_ROOT=/path/to/your/art
DATA_DIR=~/.artwall
PORT=8080
```

Artwall never changes, moves, or deletes the user's files in `ART_ROOT`. It only adds its own folder there, `.artwall-data`, with the generated thumbnails. `DATA_DIR` contains the catalog and configuration.

### Phase 2: Scanner and catalog

Implement recursive scanning with:

- Supported image-format filtering.
- Hidden-file and thumbnail-directory exclusions.
- Stable artwork IDs combining full-file SHA-256 and the normalized relative path.
- Filename, folder, dimensions, orientation, file size, and modification time.
- EXIF/IPTC metadata where available.
- Optional sidecar JSON/CSV metadata for title, artist, year, and tags.
- Rescans on request that SHA-256 hash every cataloged file; startup and automatic scans reuse the stored hash of files whose path, size, and modified time are unchanged (ADR-0001).

Use SQLite tables for artwork metadata and FTS5 for full-text search. Search should support query terms, folder/collection filters, orientation, and pagination.

Filenames, folders, and optional sidecar metadata are important because artwork files often lack useful EXIF metadata.

### Phase 3: Thumbnails, API, and UI

Generate small thumbnails on demand with Pillow and cache them in `ART_ROOT/.artwall-data`. Apply EXIF orientation before resizing.

Initial API endpoints:

```text
GET  /api/art?limit=&offset=
GET  /api/art/{id}
GET  /api/art/thumbnail?id=
GET  /api/art/original?id=
POST /api/rescan
```

Return approximately 24–48 results per page. Do not send the entire collection to the browser.

Build the first UI with TypeScript and React components, using TailwindCSS for styling and Vite for the production build. The #17 smoke slice starts with the responsive thumbnail grid and lazy placeholders; the remaining items are later-ticket additions:

- Search field.
- Folder and collection filters.
- Responsive thumbnail grid.
- Artwork detail view.
- Favorite toggle.
- Random artwork.
- Send button.

Use lazy loading and thumbnails rather than full-resolution originals in the grid.

### Phase 4: Sending abstraction

Define a small sender interface so the UI does not contain TV or Home Assistant logic:

```python
class Sender(Protocol):
    async def send(
        self,
        artwork: Artwork,
        options: SendOptions,
    ) -> SendResult:
        ...
```

Implement `MockSender` for local development. It should log the requested artwork and options and return a simulated result. The local UI should make it clear that no real TV was contacted.

Possible later implementations:

- `HomeAssistantSender`: calls FrameDeck through Home Assistant.
- `DirectFrameSender`: optional experiment using FrameDeck's reusable TV code.

FrameDeck's `frame/tv.py` and `art/pipeline.py` are Home Assistant-independent, so direct sending is technically possible. It is not the initial recommendation because it would require pairing, token persistence, quality checks, reuse/deduplication, slot handling, TV library management, and firmware-specific error handling. Home Assistant is the simpler sending broker.

### Phase 5: Local tests

Test without Home Assistant:

1. Scanner and full-rescan behavior.
2. SQLite search and pagination.
3. Thumbnail generation and caching.
4. React UI behavior with mocked API responses.
5. Sender behavior with `MockSender`.
6. Home Assistant request payloads against a mock HTTP server.
7. Search and pagination performance with a generated large catalog.

FrameDeck's simulated TV can be useful later for sender integration tests.

### Phase 6: Package as a Home Assistant App

Use the official [`home-assistant/apps-example`](https://github.com/home-assistant/apps-example) repository as the packaging template. The same Python application should remain the core; packaging adds the container and App configuration.

Relevant App settings, not a complete configuration:

```yaml
ingress: true
ingress_port: 8080

map:
  - type: media
    read_only: false # For the thumbnails in .artwall-data

# Add only when sending through Home Assistant is required:
homeassistant_api: true
```

Expected behavior:

- The gallery appears in Home Assistant's sidebar through ingress.
- Home Assistant handles login, avoiding a separate family password system.
- The App reads artwork from the mounted `/media` folder, and writes only its own `.artwall-data` folder there.
- The App's private `/data` directory stores SQLite and the settings.
- Relative URLs and the ingress forwarded-prefix header are handled correctly.

### Phase 7: Home Assistant sending integration

For an App deployment, the current Supervisor API provides a Home Assistant Core API proxy. The App can call FrameDeck through it:

```http
POST http://supervisor/core/api/services/framedeck/send_picture
Authorization: Bearer ${SUPERVISOR_TOKEN}
Content-Type: application/json
```

Example request body:

```json
{
  "entity_id": "media_player.living_room_frame",
  "source": "/media/art/Artist/Artwork.jpg",
  "title": "Artwork title",
  "subtitle": "Artist",
  "reuse": true
}
```

Because the App and Home Assistant can both see the mounted media folder, a shared `/media/...` source is preferable to transferring the original through the App.

Security considerations:

- The current Supervisor documentation says `homeassistant_api: true` makes the App act as a Home Assistant administrator through the proxy. Enable it only when needed and review the permission carefully.
- If Artwall remains standalone rather than running as an App, use a server-side Home Assistant long-lived token instead. Never put that token in browser code.
- Ensure the source URL or path is reachable by Home Assistant. A path on the Mac is not sufficient unless Home Assistant can also access it.
- Do not expose an unauthenticated App port. Use ingress or another authenticated deployment.

### Phase 8: Deployment and publishing

Test in this order:

1. Plain Docker build.
2. Official App development environment with Home Assistant and FrameDeck.
3. Local App on Home Assistant OS with mounted media.
4. Real Frame send test.

If desired, publish Artwall as a separate App repository. Keep private catalogs, artwork metadata, tokens, and TV pairing information out of public repositories.

## Suggested next steps

- [ ] Create the Artwall repository and Python project skeleton.
- [ ] Implement the scanner and SQLite catalog using a small fixture folder.
- [ ] Add thumbnail generation and the first paginated API.
- [ ] Build the basic gallery UI.
- [ ] Add `MockSender` and complete local tests.
- [ ] Test search and pagination with a large generated catalog.
- [ ] Add the Home Assistant sender and mock its HTTP contract.
- [ ] Package the App and test the ingress/media/API integration.

## References

- FrameDeck repository: `/Users/marcel/Developer/ha-framedeck`
- FrameDeck actions and source handling: `README.md`, `docs/actions.md`, and `custom_components/framedeck/sources.py` in that repository
- Home Assistant App example: https://github.com/home-assistant/apps-example
- Home Assistant App communication: https://contributors.home-assistant.io/apps/guides/communication/
- Home Assistant ingress: https://contributors.home-assistant.io/apps/guides/ingress/
