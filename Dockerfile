# Artwall in one image, for plain Docker and as a Home Assistant app. The README
# tells how to run it, and home_assistant/ is the app.

# The frontend is the same for every processor, so it is built on the builder's own.
FROM --platform=$BUILDPLATFORM node:24-trixie-slim AS frontend
WORKDIR /build
RUN npm install --global pnpm@12.9.1
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY frontend/package.json frontend/
RUN pnpm install --frozen-lockfile --filter artwall-frontend
COPY frontend frontend
# The list of codes, which the server and the frontend both read.
COPY backend/src/artwall/core/codes.json backend/src/artwall/core/
RUN pnpm --dir frontend build

FROM python:3.13-slim-trixie AS server
COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /build
COPY backend/pyproject.toml backend/uv.lock backend/LICENSE ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/src src
COPY --from=frontend /build/backend/src/artwall/static src/artwall/static
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.13-slim-trixie
COPY --from=server /build/.venv /build/.venv
# Folders of the user go over these two. Without them Artwall says what is missing.
ENV PATH=/build/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8080 \
    ART_ROOT=/art \
    DATA_DIR=/data
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --start-interval=2s \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/api/health', timeout=4)"]
# Home Assistant reads these to know that an image is an app.
ARG VERSION=dev
LABEL org.opencontainers.image.title="Artwall" \
      org.opencontainers.image.description="A wall for your own art" \
      org.opencontainers.image.source="https://github.com/mhjmaas/ArtWall" \
      org.opencontainers.image.licenses="LicenseRef-MIT-Commons-Clause AND MIT" \
      org.opencontainers.image.version="$VERSION" \
      io.hass.type="app" \
      io.hass.version="$VERSION"
CMD ["python", "-m", "artwall"]
