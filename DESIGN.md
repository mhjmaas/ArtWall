---
name: Artwall
description: A quiet, artwork-first local gallery.
colors:
  ground: "#151817"
  surface: "#202521"
  frame: "#2c332e"
  ink: "#f4f1e8"
  muted: "#bcc7bb"
  line: "#46534a"
  accent: "#e0bd78"
typography:
  display:
    fontFamily: "Avenir Next, Segoe UI, sans-serif"
    fontSize: "clamp(2.5rem, 7vw, 5rem)"
    fontWeight: 600
    lineHeight: 0.95
    letterSpacing: "-0.04em"
  title:
    fontFamily: "Avenir Next, Segoe UI, sans-serif"
    fontSize: "1.05rem"
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: "-0.015em"
  body:
    fontFamily: "Avenir Next, Segoe UI, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  button:
    fontFamily: "Avenir Next, Segoe UI, sans-serif"
    fontSize: "0.85rem"
    fontWeight: 600
  placeholder:
    fontFamily: "Avenir Next, Segoe UI, sans-serif"
    fontSize: "0.9rem"
    fontWeight: 400
  label:
    fontFamily: "Avenir Next, Segoe UI, sans-serif"
    fontSize: "0.82rem"
    fontWeight: 400
    lineHeight: 1.45
  status:
    fontFamily: "Avenir Next, Segoe UI, sans-serif"
    fontSize: "0.95rem"
    fontWeight: 400
rounded:
  sm: "0px"
spacing:
  sm: "0.75rem"
  md: "1rem"
  lg: "1.5rem"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.ground}"
    rounded: "{rounded.sm}"
    padding: "0.6875rem 1.0625rem"
  button-secondary:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "0.75rem 1rem"
  artwork-card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "0.75rem"
---

# Design System: Artwall

## Overview

**Creative North Star: "Quiet Gallery"**

Artwall is a calm, precise local gallery: the artwork and the user's collection remain the focus, while the interface stays quiet enough to browse without distraction. Dark olive-charcoal surfaces and warm ivory typography create a low-light reading environment; brass is used sparingly for actions and focus.

The wall is compact and scannable, with framed image placeholders, clear titles, and restrained depth. It avoids decorative chrome and busy dashboard patterns so the collection feels personal rather than like a content-management tool.

**Key Characteristics:**
- Artwork-first hierarchy and generous visual breathing room.
- Muted olive surfaces with warm brass accents.
- Clean system sans typography and square, framed cards.
- Soft ambient depth without heavy elevation.

## Colors

The palette is **Olive and brass**: deep muted green-charcoal surfaces, warm ivory text, and a restrained brass accent.

### Primary
- **Brass Accent** (#e0bd78): primary actions, keyboard focus, and selection; its rarity keeps the artwork in charge.

### Neutral
- **Gallery Ground** (#151817): the page background.
- **Surface Olive** (#202521): artwork cards and raised content surfaces.
- **Frame Green** (#2c332e): image frames and placeholder fields.
- **Ivory Ink** (#f4f1e8): primary text and high-contrast labels.
- **Muted Sage** (#bcc7bb): secondary text, paths, and status copy.
- **Line Green** (#46534a): borders and dividers.

**The Artwork First Rule.** The accent is reserved for actions and focus; it should not become a background wash or compete with the artwork.

## Typography

**Display Font:** Avenir Next with Segoe UI and sans-serif fallbacks
**Body Font:** Avenir Next with Segoe UI and sans-serif fallbacks

**Character:** A clean, familiar system sans keeps metadata and controls legible without giving the gallery a corporate or editorial voice.

### Hierarchy
- **Display** (600, `clamp(2.5rem, 7vw, 5rem)`, 0.95 line height, -0.04em tracking): the Artwall wordmark.
- **Title** (600, 1.05rem, 1.3 line height, -0.015em tracking): artwork titles.
- **Body** (400, 1rem, 1.5 line height): descriptions and primary supporting copy.
- **Label** (400, 0.82rem, 1.45 line height): paths, counts, and scan status.

## Layout

The page uses a full-height ground with a centered maximum width of 90rem. The header places the wordmark and primary rescan action at opposite ends; the wall sits below a compact status/count row.

Below 768px, artwork cards use a vertical multi-column grid with 0.75rem gaps. At 768px and above, the wall uses horizontal scrolling rows with 1.5rem gaps. Image frames use a 4:3 aspect ratio and contain the image without cropping it. Large loaded walls virtualize offscreen cards and rows; thumbnails load lazily through a bounded in-memory LRU. A manual Load more control remains available as a fallback beside automatic edge prefetching.

## Elevation & Depth

The system is **layered and grounded**: tonal surfaces and thin borders establish hierarchy, while a soft ambient shadow gives cards a gentle physical presence. It does not use heavy drop shadows or floating modal-style elevation.

### Shadow Vocabulary
- **Card ambient** (`0 14px 28px rgba(0, 0, 0, 0.16)`): resting artwork cards only; subtle enough to preserve the quiet gallery mood.

## Shapes

Cards, buttons, and image frames use square corners (0px radius). Thin 1px borders define containers, and the 4:3 image frame clips only the preview area while preserving the artwork's aspect ratio with `object-fit: contain`.

## Components

### Buttons
- **Shape:** Square corners (0px) with a 1px border.
- **Primary:** Brass background with Gallery Ground text; compact vertical padding and generous horizontal padding.
- **Secondary:** Transparent background with Ivory Ink text and Line Green border.
- **Hover / Focus:** Primary hover moves to Ivory Ink; secondary hover uses the accent border and text. Both retain a visible 3px accent focus outline with 4px offset.
- **Disabled:** Reduced opacity and a wait cursor while a request is in flight.

### Cards / Containers
- **Corner Style:** Square (0px).
- **Background:** Surface Olive with a Line Green border.
- **Shadow Strategy:** Card ambient shadow from Elevation & Depth.
- **Internal Padding:** 0.75rem on small screens, with slightly larger horizontal padding at the small breakpoint.
- **Preview:** Frame Green behind a lazy-loaded thumbnail, with explicit loading and unavailable placeholder states.

### Status / Metadata

Scan status and catalog count use Muted Sage, compact label typography, and a polite live region for scan feedback. Errors use the accent border and Ivory Ink text rather than introducing another color.

## Do's and Don'ts

### Do:
- **Do** keep artwork previews and titles ahead of decorative interface elements.
- **Do** use the brass accent sparingly for actions, focus, and selection.
- **Do** preserve visible placeholders while thumbnails load or become unavailable.
- **Do** retain square frames, thin borders, and soft ambient depth.

### Don't:
- **Don't** add decorative chrome or dashboard-like density to the wall.
- **Don't** use heavy shadows, large radii, or accent background washes that would change the approved quiet-gallery character.
- **Don't** replace lazy thumbnail placeholders with full-resolution originals in the wall.
