# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

FastAPI + TypeScript/React/TailwindCSS (confirmed): Python with FastAPI and a TypeScript/React frontend styled with TailwindCSS. Vite builds the frontend assets with pnpm. One image runs it in Docker and as a Home Assistant App, and the interface remains a web app.

## Users

Household members and family browsing their own local artwork collection. They want to find and explore artwork and send selected pieces to a Frame TV without managing a separate catalog or installing anything for the TV.

## Product Purpose

ArtWall is a local-first artwork gallery for browsing, searching, and exploring artwork stored on the local filesystem. It lets household members send selected pieces to one or more Frame TVs directly, over the local network. The gallery remains usable without a TV and without Home Assistant, which is only another place to run it.

## Positioning

A local-first web gallery with a separable sending boundary: browsing and searching do not depend on a TV, and sending needs only the TV's address and its owner's consent on the remote.

## Operating Context

Artwork is stored on the user's local filesystem. The first interface is a standalone web app; the same app also runs in Docker, and as a Home Assistant App served through ingress. Both send to the TVs in the same way.

## Capabilities and Constraints

Confirmed for the first release:

- Browse, search, and explore a local artwork collection.
- Add a picture from the app, cropped to 16:9 or whole, and save it in the art folder.
- Send selected artwork directly to Frame TVs, each with a name, one of them the favorite.
- Run as a standalone web app, in Docker, and as a Home Assistant App.
- Use FastAPI with TypeScript, React, and TailwindCSS, built with Vite and managed with pnpm.

Open decisions and planning references:

- Sending through FrameDeck, for automations in Home Assistant, is an optional extra that nobody has asked for yet (`docs/adr/0004-sending-directly-to-frame-tvs.md`).
- The proposed 80,000-item scale, SQLite/FTS5 catalog, sidecar metadata, thumbnail caching, read-only originals, and sender implementations in `GLOSSARY.md` remain planning material until confirmed.

## Brand Commitments

ArtWall is the product name. The approved visual direction is "A wall, a ledge, a label": framed art on a painted plaster wall, controls on a ledge, words on labels, and one red dot for the artwork on the Frame. It comes in a daylight and an evening light. Durable visual tokens and component guidance live in `DESIGN.md`.

## Evidence on Hand

- `GLOSSARY.md` — existing ArtWall vocabulary.
- `docs/adr/0001-content-hash-artwork-identity.md` — existing artwork identity decision.
- `frontend/` contains the React/TypeScript source; `backend/artwall/static/` contains the Vite-built assets served by FastAPI.
- `DESIGN.md` — approved visual tokens and rules, with the details of each part in `docs/design/`.

## Product Principles

- Local-first: the gallery is centered on the user's own filesystem collection.
- Family-facing: browsing, searching, and exploring are the primary workflows.
- Separable sending: what talks to the TVs is distinct from core browsing.
- Web-first, HA-later: use a web app now and preserve a path to Home Assistant App packaging.
