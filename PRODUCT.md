# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

FastAPI + plain web (confirmed): Python with FastAPI and a plain HTML, CSS, and JavaScript frontend. Later Home Assistant App packaging is planned, but the interface remains a web app.

## Users

Household members and family browsing their own local artwork collection. They want to find and explore artwork and send selected pieces to a Frame TV without managing a separate catalog or TV protocol.

## Product Purpose

ArtWall is a local-first artwork gallery for browsing, searching, and exploring artwork stored on the local filesystem. It lets household members send selected pieces to a Frame TV through a separate Home Assistant integration. The gallery remains usable independently of Home Assistant; Home Assistant is introduced for deployment and sending when needed.

## Positioning

A local-first web gallery with a separable sending boundary: browsing and searching do not depend on the TV integration, and Home Assistant can be connected later rather than being required for the core gallery.

## Operating Context

Artwork is stored on the user's local filesystem. The first interface is a standalone web app; the planned later deployment is a Home Assistant App served through ingress, with Frame TV sending handled by a separate Home Assistant integration.

## Capabilities and Constraints

Confirmed for the first release:

- Browse, search, and explore a local artwork collection.
- Send selected artwork to a Frame TV through a separate Home Assistant integration.
- Start as a standalone web app and later package it as a Home Assistant App.
- Use FastAPI with plain HTML, CSS, and JavaScript.

Open decisions and planning references:

- The exact Home Assistant integration and API contract are undecided. `PLAN.md` names FrameDeck, but this interview did not confirm that integration.
- The proposed 80,000-item scale, SQLite/FTS5 catalog, sidecar metadata, thumbnail caching, read-only originals, and sender implementations in `PLAN.md` and `GLOSSARY.md` remain planning material until confirmed.

## Brand Commitments

ArtWall is the product name. No visual direction, palette, typography, or brand assets have been confirmed.

## Evidence on Hand

- `PLAN.md` — existing standalone-first architecture and phased implementation plan.
- `GLOSSARY.md` — existing ArtWall vocabulary.
- `docs/adr/0001-content-hash-artwork-identity.md` — existing artwork identity decision.
- No visual implementation, `DESIGN.md`, or brand assets were present at initialization.

## Product Principles

- Local-first: the gallery is centered on the user's own filesystem collection.
- Family-facing: browsing, searching, and exploring are the primary workflows.
- Separable sending: the TV/Home Assistant integration is distinct from core browsing.
- Web-first, HA-later: use a web app now and preserve a path to Home Assistant App packaging.
