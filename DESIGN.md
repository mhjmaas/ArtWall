---
name: Artwall
description: A wall of framed art, with a ledge for controls and labels for words.
colors:
  wall: "#b9c3bf"
  on-wall: "#161c1a"
  on-wall-soft: "#37423e"
  ledge: "#f4f6f3"
  ledge-lip: "#ffffff"
  on-ledge: "#161c1a"
  on-ledge-soft: "#525c58"
  ledge-line: "#cdd4cf"
  label: "#fbfcfa"
  label-line: "#d5dad6"
  on-label: "#161c1a"
  on-label-soft: "#525c58"
  ink: "#161c1a"
  dot: "#c8141f"
  frame-black: "#211d1a"
  frame-walnut: "#5a3a26"
  frame-oak: "#b48a57"
  frame-white: "#f3f2ee"
  screen: "#14181a"
  on-screen: "#aab4af"
  picture-loading: "#98a19d"
  picture-unavailable: "#e9ece8"
  evening-wall: "#39423f"
  evening-on-wall: "#f1f4f1"
  evening-on-wall-soft: "#c3ccc7"
  evening-ledge: "#1f2523"
  evening-ledge-lip: "#4b5551"
  evening-on-ledge: "#f1f4f1"
  evening-on-ledge-soft: "#c3ccc7"
  evening-ledge-line: "#3d4743"
  evening-label: "#e9ece8"
  evening-label-line: "#c6ccc8"
  evening-picture-loading: "#59635f"
typography:
  wall-lettering:
    fontFamily: "Ysabeau, Gill Sans, Optima, sans-serif"
    fontSize: "clamp(2.75rem, 5.4vw, 4.875rem)"
    fontWeight: 600
    lineHeight: 1
    letterSpacing: "-0.02em"
  label-title:
    fontFamily: "Ysabeau Office, Gill Sans, Optima, sans-serif"
    fontSize: "1.6875rem"
    fontWeight: 700
    lineHeight: 1.12
    letterSpacing: "-0.015em"
  body:
    fontFamily: "Ysabeau Office, Gill Sans, Optima, sans-serif"
    fontSize: "1rem"
    fontWeight: 500
    lineHeight: 1.4
  control:
    fontFamily: "Ysabeau Office, Gill Sans, Optima, sans-serif"
    fontSize: "1rem"
    fontWeight: 700
  small:
    fontFamily: "Ysabeau Office, Gill Sans, Optima, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 500
rounded:
  none: "0px"
spacing:
  sm: "0.75rem"
  md: "1rem"
  lg: "1.5rem"
components:
  button:
    backgroundColor: "transparent"
    textColor: "{colors.on-ledge}"
    rounded: "{rounded.none}"
    height: "46px"
    padding: "0 16px"
  button-filled:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.ledge}"
    rounded: "{rounded.none}"
    height: "46px"
    padding: "0 16px"
  filter-token:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.ledge}"
    rounded: "{rounded.none}"
    height: "32px"
    padding: "0 9px"
  input-field:
    backgroundColor: "transparent"
    textColor: "{colors.on-ledge}"
    rounded: "{rounded.none}"
    height: "46px"
    padding: "0 14px"
  label-card:
    backgroundColor: "{colors.label}"
    textColor: "{colors.on-label}"
    rounded: "{rounded.none}"
---

# Design System: Artwall

This page has what holds everywhere. The details of each part are in [`docs/design/`](docs/design/):

| Page | What |
| --- | --- |
| [Logo](docs/design/logo.md) | Its shape, where it is, and when it moves to the ledge |
| [The wall](docs/design/wall.md) | The hang, the distance, sections, framed pictures, notices, an empty wall, and the shadows of the first scan |
| [The ledge and the menu](docs/design/ledge-and-menu.md) | The ledge and its map, the foot of a card, and the menu |
| [Finding art](docs/design/finding-art.md) | The filter drawer, its options, and the filter tokens |
| [One artwork](docs/design/artwork.md) | An artwork's page and label, the edit form, and looking details up |
| [Adding art](docs/design/adding-art.md) | Where it starts, the picture on the Frame, the crop, the folder and the kind, where it ends, and what is refused |
| [Sending and Frames](docs/design/sending.md) | The send button, mats, several Frames, and connecting them |
| [Settings](docs/design/settings.md) | The page, its parts, and the metadata sources |
| [The Curator at work](docs/design/curator.md) | What it shows while it works, and trying the first works |
| [Motion](docs/design/motion.md) | Every movement, with its duration |

The drawings are in the canvas "Artwall redesign". Where a drawing, these pages, and the app differ, the app is right, and the others follow it.

## Overview

**Creative North Star: "A wall, a ledge, a label"**

Artwall looks like a room with art in it. Pictures hang on the wall, controls sit on the ledge, and words about a picture go on its label. Nothing else is drawn on top of the art.

The wall is painted plaster in a cool gray-green, lit from the top left. Frames are real objects with thickness and shadow. The interface has no accent color, so the only strong color on screen is the art, and one red dot.

**Key Characteristics:**
- Art first. Interface is ink on paper-pale surfaces.
- Two lights for the same room: daylight and evening.
- Square corners everywhere except the red dot.
- One type family with a gallery-signage character.

## Colors

Tokens live in `frontend/src/styles/tokens.css`. Components use the names without a prefix. The `--evening-*` values replace them when the root element has `data-light="evening"`; nothing else has to change.

| Token | Daylight | Evening | Use |
| --- | --- | --- | --- |
| `wall` | `#b9c3bf` | `#39423f` | The wall behind the art |
| `on-wall` | `#161c1a` | `#f1f4f1` | Text on the wall |
| `on-wall-soft` | `#37423e` | `#c3ccc7` | Secondary text on the wall |
| `ledge` | `#f4f6f3` | `#1f2523` | Surface for controls |
| `ledge-lip` | `#ffffff` | `#4b5551` | The ledge's lit front edge |
| `on-ledge` | `#161c1a` | `#f1f4f1` | Text and controls on the ledge |
| `on-ledge-soft` | `#525c58` | `#c3ccc7` | Secondary text on the ledge |
| `ledge-line` | `#cdd4cf` | `#3d4743` | Dividers and hover on the ledge |
| `label` | `#fbfcfa` | `#e9ece8` | Surface for words about a picture |
| `label-line` | `#d5dad6` | `#c6ccc8` | Dividers on a label |
| `on-label` | `#161c1a` | `#161c1a` | Text on a label |
| `on-label-soft` | `#525c58` | `#525c58` | Secondary text on a label |
| `field` | `#ffffff` | `#ffffff` | The ground of a form field on a label |
| `field-line` | `#828d88` | `#828d88` | Its border |
| `note` | `#dfe7e3` | `#dfe7e3` | The ground of a note or a found value on a label |
| `note-strong` | `#c4dacf` | `#c4dacf` | Over a field for a moment, when a found value is filled in |
| `picture-loading` | `#98a19d` | `#59635f` | A picture that is still loading |
| `dot` | `#c8141f` | `#c8141f` | The red dot |

Behind transparent parts of an artwork is `picture-ground`, `#98a19d` in both lights, so the artwork never changes with the light.

`shade`, `glow`, and `spotlight` color the shadows, the daylight falling across the wall, and the evening light behind each frame.

**The Red Dot Rule.** The dot is the gallery sticker. It marks the artwork on the Frame, the Send button, and the position marker on the wall map. There is one exception: "Finish setting up" in the menu has it, because that waits for the user. It is never a general accent, a hover color, or an error color.

**The Surface Rule.** `.wall-surface`, `.ledge`, and `.label-card` each set `--surface`, `--surface-ink`, `--surface-soft`, and `--surface-fill-ink`. Controls and text use those, so the same button works on every surface in both lights.

All text meets 4.5:1 on its surface in both lights.

## Typography

**Wall lettering:** Ysabeau 600, 44 to 78px. Words painted on the wall (40 to 52px on an empty wall).
**Labels, lists, and controls:** Ysabeau Office 500, 600, and 700.

Both are bundled with the app in their Latin and Latin Extended subsets and served by Artwall itself. Their license ships as `/static/ysabeau-OFL.txt`.

- **Wall lettering** (600, `clamp(2.75rem, 5.4vw, 4.875rem)`, line height 1, -0.02em): `.wall-lettering`.
- **Label title** (700, 1.6875rem, 1.12, -0.015em): the artwork title on its detail label. Artist (600) and year (500) follow at 1.1875rem, and the style and the description at 1.0625rem.
- **Body** (500, 1rem, 1.4): everything else, up to 1.125rem for fields and messages. Use 600 for secondary lines on the wall and 700 for controls and headings.
- **Small** (500, 0.9375rem): paths, field names, and tokens.

Nothing is smaller than 15px, with these exceptions at 14px: "Send to" above the name of a Frame on the send button, the soft line in a row with a check box, and in the Curator's log the seconds and the text of a task, which is in the system's monospaced font.

## Layout

The wall fills the window above the ledge and moves sideways as one surface on every screen. It never scrolls up or down. Its height uses `dvh`, and the ledge keeps clear of safe areas with `--safe-bottom` and the like, never with `env()` itself, which counts wrongly in Home Assistant.

A picture's place on the wall is 16:9, the shape of the Frame. An artwork in another shape hangs whole and centered in its place, in a frame of its own shape. Art on the wall is never cropped.

How artwork hangs is on the page about [the wall](docs/design/wall.md), and how a single one is placed on the page about [one artwork](docs/design/artwork.md).

## Elevation & Depth

Light falls from the top left, so every shadow falls down and to the right.

- **Frame:** a lit top-left edge, a dark bottom-right edge, and three soft shadows that reach 8px right and 22px down, or 20px and 48px on the detail page.
- **Picture:** a faint inner shadow along the top and left, cast by the frame.
- **Label:** one tight and one soft shadow, shallower than a frame's.
- **Ledge:** a 5px lip and a soft shadow on the wall above it.
- **Evening:** a warm light on the wall behind each frame. It goes along with the frame wherever the frame moves to another place, and so does the red dot of a Frame.

The plaster is a seamless 512px tile of fine, even grain (`frontend/src/assets/plaster.webp`). It is neutral gray and blended with soft light, so it takes the color of the wall. Keep it subtle: if the texture is noticed before the art, it is too strong.

## Shapes

Every corner is square except the red dot. Control borders are 1.5px of ink.

## Components

These are used everywhere. The others are on the page of their part.

### Label

`.label-card` holds words about a picture, and messages. It stays pale in the evening.

### Buttons and links

- **Button** (`.button`): 46px high with an ink border. Hover fills it with ink.
- **Filled** (`.button-filled`): for the one main action in view.
- **Icon** (`.button-icon`): 46px square. `IconButton` gives it an accessible name, which is also its tooltip.
- **Text link** (`.text-link`): bold and underlined. Hover thickens the line.

### Text field

`.input-field` is 46px high with an ink border and has a visible label. `.search-field` looks the same, and holds an icon, the filter tokens, and the words.

### States

- **Focus:** a 3px outline of the current ink, 3px away. Fields use 2px with no gap.
- **Disabled:** 40% opacity. Icon buttons use `aria-disabled` at the first and last artwork or distance, so they keep the keyboard focus. "Random work" does too when nothing matches, and its tooltip then says why. "Test the model" does too, with the reason beside it.
- **Hover:** only where the pointer can hover, so touch leaves no stuck state.
- **Touch:** targets are at least 44px on touch layouts.

## Motion

Frames settle, and controls change quickly. What travels across the screen starts gently, and nobody has to wait for it: controls work meanwhile, and another change goes on from where everything is. The durations are tokens, which become zero under `prefers-reduced-motion`. [Motion](docs/design/motion.md) has every movement.

## Do's and Don'ts

### Do:

- **Do** put controls on the ledge and words on a label. What finishes the work in a card is at the foot of that card, where the window has room for cards beside each other.
- **Do** take colors from the surface instead of naming a light in a component.
- **Do** show the whole artwork, in its own shape. Only the small covers of options and pictures of results are cropped. A user can crop a picture while adding it, and what is saved is then the whole artwork.

### Don't:

- **Don't** draw text, icons, or badges on top of the art.
- **Don't** use the red dot's color for anything but the dot, and don't give the dot another meaning.
- **Don't** round corners or add shadows that fall another way.
- **Don't** set text below 15px. The exceptions are under Typography.
