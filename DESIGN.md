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

**The Red Dot Rule.** The dot is the gallery sticker. It marks the artwork on the Frame, the Send button, and the position marker on the wall map. It is never a general accent, a hover color, or an error color.

**The Surface Rule.** `.wall-surface`, `.ledge`, and `.label-card` each set `--surface`, `--surface-ink`, `--surface-soft`, and `--surface-fill-ink`. Controls and text use those, so the same button works on every surface in both lights.

All text meets 4.5:1 on its surface in both lights.

## Logo

The name on two lines, "Art" above "wa", like the title of an exhibition. The two l's of "wall" run the full height. They are the wall, and "Art" stands against it.

- **One ink in two strengths:** "wall" is at 60% of "Art", so the two l's read as a part of "wa" and the wall steps back behind the art. The surface gives the ink, so it is pale in the evening. It is never red. Where only one strength is possible, all of it is at full strength.
- **On the wall of art** (`PaintedLogo`): painted at the very start, above the first heading and in line with it, 84px high and 46px from the top (30px on a wall under 500px high). On phones it is 56px high, 22px from the left and 20px from the top. It moves away with the art. The column of the first heading is at least as wide as the logo, also where there is no heading. A wall too low for the logo above the heading, such as over the filter drawer, does not have it.
- **In the corner** (`Logo` with `place="corner"`): exactly where it is at the start of the wall, 64px from the left and 46px from the top of the window, whatever the cards do, so that it stays when another page opens. In the first-time setup from 1024px wide and 640px high, with the words below it, and in Settings and on the Curator's page from 1616px, where the cards leave room beside them.
- **On the ledge** (`Logo`): 44px high, at the left end, in the same place on every page. On the wall it is the way back to the start, and fades in once the painted one has gone. In Settings and on the Curator's page it stands before the way back in windows without room in the corner, except on phones. In the first-time setup it is there on the first step.
- **Paint:** on the wall it has the grain of the plaster on it, and never hangs behind or over art. An artwork's page has no logo, because the art has the wall to itself there.
- **Never twice on a screen:** while it is painted on the wall in view, it is not on the ledge, and the search field is wider by its place. Once the painted one has gone, the field makes room in 250ms, and only then the logo fades in within 150ms. On the way back the logo fades out first. So they never overlap, also when the wall turns back halfway. Only the keyboard's focus keeps the logo there.
- **Small form:** A above w against the same two l's, for app icons and wherever the logo would be under 40px high.
- **Free space:** as much as the two l's are wide, on every side.

The letters are Ysabeau 600. `frontend/src/assets/logo.svg` has the shape and both strengths. The small form is `frontend/public/icon.svg`, for the browser's tab. `apple-touch-icon.png` beside it and `home_assistant/icon.png` are the same, on plaster.

## Typography

**Wall lettering:** Ysabeau 600, 44 to 78px. Words painted on the wall (40 to 52px on an empty wall).
**Labels, lists, and controls:** Ysabeau Office 500, 600, and 700.

Both are bundled with the app in their Latin and Latin Extended subsets and served by Artwall itself. Their license ships as `/static/ysabeau-OFL.txt`.

- **Wall lettering** (600, `clamp(2.75rem, 5.4vw, 4.875rem)`, line height 1, -0.02em): `.wall-lettering`.
- **Label title** (700, 1.6875rem, 1.12, -0.015em): the artwork title on its detail label. Artist (600) and year (500) follow at 1.1875rem, and the style and the description at 1.0625rem.
- **Body** (500, 1rem, 1.4): everything else, up to 1.125rem for fields and messages. Use 600 for secondary lines on the wall and 700 for controls and headings.
- **Small** (500, 0.9375rem): paths, field names, and tokens.

Nothing is smaller than 15px.

## Layout

The wall fills the window above the ledge and moves sideways as one surface on every screen. It never scrolls up or down. Its height uses `dvh`, and the ledge keeps clear of safe areas with `--safe-bottom` and the like, never with `env()` itself, which counts wrongly in Home Assistant.

A picture's place on the wall is 16:9, the shape of the Frame. An artwork in another shape hangs whole and centered in its place, in a frame of its own shape. Art on the wall is never cropped.

**The hang.** `frontend/src/hang.ts` works out every place from an artwork's position in the Active result set and the size of the wall, never from loaded artwork. The sizes of the sections count too. Artwork hangs in groups that repeat along the wall and start over in each section (`hangGroups.ts`). A large place is two small places and a gap wide, and spans two rows.

| Wall height | Rows | Gap |
| --- | ---: | ---: |
| under 470px | 2 | 30px |
| under 660px | 3 | 34px |
| under 960px | 4 | 34px |
| 960px and up | 5 | 24px |

**Distance.** "Step closer" and "Step back" on the ledge hang from 2 to 6 rows instead. The chosen number of rows is remembered on the device and stays the same when the window changes. Until then the table applies. Phones keep their one layout, also on their side (a wall under 470px high), and have no such buttons.

- **Closest**, 2 rows: a label hangs 14px below every frame. Artworks are 64px apart and rows 96px, and groups all hang at the same height.
- **Furthest**, 6 rows: the gap is 24px, as with 5 rows.
- While the filter drawer makes the wall lower, it hangs what the table says for that height, but never more rows than were chosen. The choice itself stays, and comes back with the height.
- A place is at most as wide as the screen less 24px on either side. Where a large place would be wider, only groups without one hang.
- The artwork nearest to the middle of the screen stays in view, unless the wall is at its start. Until the wall is scrolled, every step keeps that same artwork.

Between groups the gap is 1.2 times as wide, and groups hang up to 1.6% of the wall's height higher or lower, so the wall never reads as a grid. Below 640px wide, a group is 82% of the screen (at most 420px), so the next one shows at the edge, and the gap is 14px.

A last group with fewer artworks than places is as high as what hangs in it, in the middle of the wall.

**Sections.** A heading stands before the first artwork of its section, in the middle of the wall's height: the name in wall lettering (8.8% of the wall's height, from 44 to 78px, and 44px on phones), and under it the parent folders and the number of works (600, 1.125rem). Artwork directly in the art root has no heading. When the wall is grouped by something else, the name is that style, artist, year, tag, or collection, without a path. A search and filters that do not make the groups follow in the same line as the path, such as "in Seascapes, matching “boats”", worded in `wallSections.ts`. They are the heading of artwork directly in the art root then.

- **Width:** as wide as its words, at most 520px or 70% of the screen. `headingFit.ts` measures them once the fonts have loaded. A longer name wraps, and shrinks to no less than 24px when it takes more than three lines.
- **Small sections**, under 8 works: 55% of that size and at most 300px wide, with the path wrapped at 150px, so that many small folders still read as a wall of art.
- **Space:** 40px after a heading (22px on phones), and 70px more than between groups after a section (30px on phones).

Only groups within a screen's width of the window are in the page. A place whose artwork is still loading shows an empty frame.

**One artwork.** `styles/detail.css` places the artwork of the detail page and its label.

- **Side by side**, from 1200px wide and 640px high: the label is 21% of the window, from 336 to 420px, and starts at the top of the frame. 54px separates everything that hangs here, and the artwork leaves 44px free at each edge, where the previous and next artworks hang partly in view. They are as high as the artwork between them, each in its own shape and frame. The page does not scroll. A label with more words than fit scrolls by itself, with a shade at its foot, and the actions below it stay in view.
- **Stacked**, in smaller windows: the label hangs 26px below the artwork and the page scrolls above a ledge that stays. Both are at most 56rem wide, and the artwork at most 65% of the window's height, so it is always seen whole.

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

### Framed picture

`FramedPicture` draws an artwork in its frame and fits it into the place its class name sizes.

- **Frames:** black ash, walnut, oak, and white. The artwork's content hash chooses, so an artwork keeps its frame wherever it hangs. Half of all frames are black, a fifth each walnut and oak, and a tenth white.
- **Thickness:** 2% of the place's width, from 3 to 9px. On the wall every frame is as thick as a small one. On the detail page it is 0.95% of the width, from 5 to 11px.
- **Sharpness:** a thumbnail is 1280px on the longest edge, enough for a large place on a high-density screen, or 640px where the picture takes up fewer pixels than that. On a high-density screen it may be enlarged by a quarter, as a large one is in the largest places. `thumbnailSize.ts` decides. The detail page shows the original, and large thumbnails for its neighbors.
- **Loading:** a calm solid color with no text or motion, or the large thumbnail of the same artwork while its original loads. Where only one size is there yet, it shows until the other one takes its place, so a frame that had a picture is never empty.
- **Unavailable:** "Picture unavailable" on a pale ground, in a 16:9 frame so the words fit.
- **Hover and focus:** inside a link or button the frame lifts 3px and its shadow grows.

### Label

`.label-card` holds words about a picture, and messages. It stays pale in the evening.

On the detail page, `ArtworkLabel` reads like a museum label: title, artist, year, style, description, collections, tags. A missing artist reads "Artist unknown"; anything else that is missing leaves no gap. Collections are underlined links to the wall. The artist and the tags are links too, with a fainter line, and tags are small. "File details" at its foot opens the facts about the file, with a list of its places instead of the file and folder when there are identical ones, "(missing)" after one that is gone, and beside it "Edit", with a pencil, opens the form. It reads "Add details" when the artist is unknown. "Curator's notes" above it opens what the Curator did, with the curation status at the other end in 600. "Unable to match" is filled with ink, because it waits for the user. "Match not confirmed" stands in the soft color on a line of its own under the status.

On the wall, `HangingLabel` shows the title and artist under an artwork that is pointed at or focused, and stays inside the screen. At the closest distance every artwork has one, at most as wide as its place, and pointing adds no other. `.wall-notice` is a small label by the ledge for changes in the art folder, a running scan, or an error while artwork hangs. For changes it keeps the same words from the first one until they are on the wall, because the scan itself is often too short to read. It also tells why an open artwork closed by itself, for 12 seconds.

### Editing

`EditForm` takes the label's place. From 1200px wide and 640px high the form is 440px wide, 34px beside the artwork, with no neighbors. The artwork stays in the middle of the wall, as high as it hung beside its label, so that it only moves to the side, and it is smaller only when the form needs the width. The form has its own place in the middle. It scrolls by itself when it does not fit. Its foot has the number of changes, "Cancel", and "Save details", and the ledge has only "Wall", which asks first, and the position. In smaller windows the artwork is 300px wide above the form, or 168px on phones, and the ledge has nothing but "Cancel", the number of changes, and "Save details".

- **Field** (`EditField`): a small bold label above the control, and at the other end, in the soft color, where the value came from: "Your file", "You", "Curator", or the name of a source, which links to its page about the artwork. A field that nobody filled in has nothing there. A problem stands under the control in bold, whose border is 3px then. Problems never use color.
- **Controls** (`.edit-input`): at least 44px high with a `field` ground and a thin `field-line` border, which becomes ink with the focus. Text is at least 16px, so phones do not zoom in. Fields that only take what is in a list have a small triangle (`.select-field`), and so does every select in the app, with square edges in place of the browser's own look.
- **Suggestions** (`SuggestField`) open in a list under the field while typing, up to 50, those that start with the words first. The arrow keys move through them, and the field keeps the focus. Style shows all of its list when it is pressed, because only those will do.
- **Tags and collections** (`NamesField`) are ink tags in the field, each with a cross that takes it off. The list ends with "Add tag “…”" for a new one.
- **Unsaved changes:** every way out asks "Leave without saving?" over a dimmed page, with "Discard" and, as the main button, "Keep editing". The question covers the foot of the card, or is a small label above the ledge where there is none. The second click of a double click does not answer it. Only closing the tab shows the browser's own question. Keys and swipes do not go on to another artwork.
- **Edits from before:** when the page went away without saving, the form opens with "Go on with your changes?" in the same place, with "Drop them" and, as the main button, "Go on". A field that was changed elsewhere since then has a row under it like a found value, with what is stored now, "Changed since your edit. Saving replaces it with yours.", and "Use".
- **After saving** the label returns, with "Details saved." under it in 600. A failed save says why in bold at the foot of the form, or above the ledge, and everything typed stays.

### Lookup

"Look it up" at the top of the form searches the metadata sources. From 1200px wide and 640px high, `LookupPanel` hangs beside the form: the artwork, the form (400 to 440px), and the results (344 to 384px), 34px apart, with the artwork still in the middle. In smaller windows it takes the form's place, with only "Back" on the ledge, and picking a result leads back to the form.

- **Results** (`ResultRow`): a 92x52px picture, cropped because it is only there to recognize the artwork, then the title on at most three lines, the artist and year, and "See it at" with the name of the source, which opens its own page in a new tab. Without a picture the place reads "No picture". The one that was picked is filled with ink.
- **Status:** one small line tells what to do or which source is still searching. A source that failed is named in bold with its reason. Results of one source stay together, in search order.
- **Found values** (`FoundRows`) hang right under their field on `note`, a pale green ground, with "Use". After that the whole field lights up in `note-strong`, which fades in 1.6 seconds, and the line reads "From" and the source behind a check mark, with "Undo", and the origin above the field makes room for it. A long description scrolls. A style that is not in the list says so. Found tags are links with a plus, the first 12 and then all.
- **Fill box** (`FillBox`): first in bold whether the form has anything of the result yet, "Nothing filled in yet.", "Nothing of this result filled in yet." when another one filled something, or "4 fields filled in from Museum.", and after filling in "Not saved yet.", unless the foot of the form beside it tells that. Then how many values differ, "Fill the 4 empty fields" as the main button, "Use everything found", and the link "Undo all" once there is more than one to undo. It stays at the foot of the results, or at the top of the form in smaller windows.
- **Sources** opens Settings at the metadata sources, over the form, which waits behind it. The way back reads "Back to editing".

### Card foot

On a large screen the ends of the ledge are far from the card that the user works in. So what finishes that work stands at the foot of the card (`CardFoot`), and the ledge is only for getting around. The foot stays in view while the card scrolls, behind a thin line on the card's own ground. From the left it has what changed, the way out, and the main button last. It is there from 1024px wide and 640px high, and for the edit form from 1200px, where that is beside the artwork. In Settings it is only there while something is not saved, because everything else is saved as it is made. In smaller windows, and so on phones and most tablets, the same controls are on the ledge.

The steps of the first-time setup have "Back" at the left of their foot, and "Skip for now" or "Next" at the right, with the number of the step on the ledge. The logo is painted in the corner of the wall then, and the words keep clear of it. In smaller windows it is at the left end of the ledge on the first step, where "Back" is on the others. On pages with cards in the middle (`.cards-ledge`), what is on the ledge starts and ends in line with the cards, so that "Back to the wall" is right below them. Where the logo on the ledge needs that space, below 1388px wide, the way back starts after it.

### Metadata sources

They are a part of Settings with two levels. The first (`SourcesOverview`) has the title "Where details come from" and groups by when Artwall asks a source: "Museums and open collections", in search order and with "Add a source" last, "When those have no match" with WikiArt and web search, and "For descriptions" beside "Who is asking". A group has a 17px heading, a soft line, and its entries in two columns, or in one where the panel is narrower than 640px.

- **Entry** (`SourceEntry`): 58px high, with a bold name, a soft line on what it is good for, its switch, and a chevron. All of it opens the source, except the switch. The switch (`.switch`, shared) is a 46x24px box with a square knob, pale at the left while off, and saves at once. What cannot work yet has no switch: WikiArt without keys and web search without a key or address say "Set up" there.
- **One source** (`OneSource`): its name with "On" or "Off" and the switch at the right, what it is, and "Try it" (`SourceTester`), whose result is one sentence on a `note` ground. WikiArt has its keys before that. Then two folds behind thin lines (`Fold`), 46px high: "How Artwall reads it", with the name, the key, the addresses, and the fields in two columns from 640px wide, and "How often Artwall asks". "Remove this source" is a text link at the end and asks first.
- **Saving:** a field is saved when it is left or with Enter (`SavedField`), and a value that is not accepted stays with its problem under it. Every way out leaves the fields too, and waits until they are saved. Nobody notices that, unless it takes longer than 300ms: then what was pressed fades to 60% and the ledge says "Saving…". When something is not accepted, the user stays and that field has the focus. From then on it counts as an unsaved change, which the ways out ask about. Only "How Artwall reads it" is saved by hand, because half an address does not work. While it differs from what is stored, the card has a foot with the number of changes, "Cancel", which drops them, and "Save source". A fold opens by itself when something in it was not accepted.
- **New source:** the same fields unfolded, and always a foot, with "Its key stays on your Artwall server.", "Cancel", and "Add source". The overview shows after that. Its limits can be set once it is stored.
- **Web search** (`WebSearchLevel`) is no source, and only the Curator uses it. It starts with the two services side by side (`.segments`, equally wide), then how to get a key (`.key-steps`, shared with WikiArt), the field, and a `ConnectionBox` that tells how it is with the key or address. The limits follow in a pair, and "Try it" last. The limits of a service that is not in use yet show what it starts with and cannot change. In the first-time setup the same fields open in place under "Add web search", without the limits and the test.
- **Your contact address** (`ContactLevel`): what it is for, the field, and "Who receives it".
- **A stored key** shows only as "A key is stored" in an empty field, with "Remove the stored key" under it.

### Sending

"Send to Frame" is the main action for an artwork: an ink button with the red dot, 52px high beside the label and 48px on the ledge. Below 768px wide it reads "Send" there. When the Frame shows the artwork already, it reads "Send again".

With several Frames (`StartSending`) the button names the favorite one, "Send to" at 14px above "Living Room Frame", and a chevron of 48px stands at its side behind a thin line. The favorite artwork is then its heart alone. Below 768px the button still reads "Send". The chevron opens `FrameChoice`, a label 8px above the button and as wide as the artwork's label, or like the menu above the ledge: each Frame has a row of 60px with a small picture of it (`FrameScreen`), its name, and what it shows or that it does not answer. The favorite is filled with ink and has the star. Choosing a row makes that Frame the favorite and closes the panel. It does not send. Escape and a press beside it change nothing (`usePopup`, which the menu uses too).

`SendPanel` takes the label's place. "Send to Frame", or the name of the Frame where there is one, is its title. Under it are the mats, four to a row, each with its name and a 44px sample, first the types and then the colors. They are radio buttons, and the chosen one has an ink outline 2px away. A real TV has more colors than names fit for: past 8 they stand six to a row without names, and the name of the chosen one is beside "Color". A mat whose width nobody measured says that it may look different on the TV. Choosing a color while there is no mat also chooses one. "Cancel" and "Send now" are at its foot, or alone on the ledge while the panel hangs below the artwork. On a phone on its side the panel hangs beside the artwork.

The artwork itself is the preview. It hangs in the Frame's 16:9 shape while the panel is open, whole, with the mat around it and a fine light line as the mat's cut edge. Without a mat the rest of the screen is black, as on the TV. Cancel brings back its own shape. A mat that was sent stays on view.

After a send the label returns, with "Now on the Living Room Frame." under it in 600. The red dot, 13px, is by the lower right corner of the artwork's frame for as long as a Frame shows it, 12px away on its page and 7px on the wall. From 900px wide the ledge of the wall has a small picture of what the favorite Frame shows, which opens that artwork. While it sends, the mat cannot change. A failure keeps the panel and the mat, says what is wrong and what to do in a box like that of a connection, with "Check its address" where that helps, and "Send now" becomes "Try again". Without a Frame, a note says that none is connected yet, and the main button is "Connect your Frame", without the dot. It leads to Settings and back to the artwork, with the mat still chosen. Escape closes the panel before it leaves the artwork, and going on to another artwork closes it too.

### Ledge

`.ledge` holds controls. Under the wall it is 76px high, or 72px on phones, with the logo, the search field, and the Filters button from the left. Phones leave the logo out. The filter drawer opens above it. While it is open, the Filters button, the map, and the icon buttons make room for one filled button that counts the matches, "Show 3,902 works", and closes the drawer. The ledge is 72px high then, with a line instead of its lip.

Under the detail page it holds the way back to the wall on the left, and the arrows to the previous and next artwork in the middle with the position between them, such as "12 of 745", or "Harbours and Boats, 12 of 1,276" where works hang in several sections. Phones leave the position out. "Random work" stands at the right end: in words from 1200px wide, as an icon on tablets, and not on phones, where the wall offers it. The actions for the artwork, Favorite and Send to Frame, join on the right before it while the label hangs below the artwork, with Favorite as its heart alone, and otherwise hang under the label.

The wall map fills the rest of the ledge from 900px wide. It has the section's path and the position, such as "47,781 of 80,214", above a strip with one segment for each section, sized by its works and 2px apart. Sections under 1/80 of the wall are drawn together. The current section is darker, and the red marker is at the position. By tag or collection, where works hang more than once, the position counts within the section: "214 of 1,276". An invisible range input over the strip takes the pointer and the keyboard: arrows go one artwork on, Page Up and Page Down one section, or a tenth of a wall that is a single section. On narrower screens the headings are enough.

Icon buttons stand together at the end of the ledge (`.wall-tools`): "Step closer" and "Step back", where the distance can change, "Random work", and last "Menu", three dots that open the menu on every screen. From 640px wide there is room for four. Phones and low walls have the menu alone, which then starts with "Open a random work".

In the page the ledge comes before the wall, so the keyboard reaches its controls without passing every artwork.

### Menu

`WallMenu` holds what is needed now and then, on a label that rises 12px above the end of the ledge: 340px wide, or as wide as a phone. It stands on its foot, so what comes and goes is at the top and the rest keeps its place. Escape, the button, and a press beside it close it, and the keyboard returns to the button. A press on the wall then does nothing else. Going on to another control closes it too. Its button is filled with ink while it is open.

From top to bottom:

- **Finish setting up** (`FinishSettingUp`), only until the first-time setup is finished: a bar of ink from side to side, 54px high, with the red dot and a chevron.
- **Open a random work**, only where the ledge has no room for it.
- **Group the wall by:** "Folder", "Style", "Artist", "Year", "Tag", and "Collection", as `.segments` in two rows of three. The wall starts over with the new groups while the menu stays open. The choice is remembered on the device. While filters make the groups, "Your filters make the groups now." stands under it.
- **Appearance:** "Light", "Dark", and "Auto", beside their name. Auto follows the device and is on until another is chosen. The choice is remembered on the device. Light and Dark are what a user calls daylight and evening.
- **Rows** from side to side, at least 60px high, each under a line in `label-line`: a name in bold and a soft line of 15px under it. A row that leads to a page is a link as a whole (`MenuLink`), with a chevron at the end and a pale ground on hover. What is wrong stands in ink and 600 in the soft line's place.
  - **Curator** (`CuratorMenuRow`) leads to its page. The line tells what it does: "Working, about 4 days left", "Paused", "The model does not answer", or "Up to date, with qwen3-vl-8b". While there is a queue to go through, a 6px bar and "14,920 of 73,480 works" stand under it, with "Pause", "Continue", or "Try again" as a text link beside them. The bar is fainter while the Curator stands still. With filters on, "Curate these 12 works" is a text link below, unless nothing matches. For everything, the Curator's page has "Curate again" on its ledge once it is done, and until then the text link "Curate everything again" in its card (`QueueProgress`). Both ask about all art, whatever filters are on.
  - **The number of works** (`CatalogStatus`), with "Checked 12 minutes ago". At the end is an arrow that goes round, 44px, for "Rescan art". It is small because Artwall mostly notices changes by itself. While a scan runs, a ring that turns takes its place and the line counts the works so far. When a rescan is needed, the line says why and the arrow becomes the text link "Rescan". It is one button in all its forms, so it keeps the focus. A running or failed scan shows on the wall too. Below, only while works or copies are missing, a line says how many of both, with "Remove for good" as a text link. It asks first (`QuestionDialog`), and Escape then goes back to the menu.
  - **Settings** leads to the page of that name. The metadata sources are reached from there.

On a phone on its side the rows stand beside the choices, and from 800px wide those stand in two columns too, so that all of it fits.

`.segments` are a few choices of which one is on, side by side in one border, 44px high. The chosen one is filled with ink.

`.button-badge` on the menu's button is a 16px square of ink with an exclamation mark, at its top right corner. It means "The catalog may be out of date", which is also the button's description. Changes that are cataloged within 10 seconds never show it, so it does not flicker.

### Frames in Settings

`FrameStep` connects one Frame, in the first-time setup and as long as there is none. A picture of the TV, 300px wide, shows what the TV does: dark, with its question "Allow Artwall to connect?", "Ready for your art", or the work that is on it. On phones it is only there while it has something to show. Beside it are the address and, once connected, the name. The connection box below tells how far it is: "Not connected yet", "Looking for your Frame…", "Found 50" The Frame" with "Connect" as a filled button, "Look at your TV" with "Stop", and "Connected". What is wrong has an ink border and the way to try again.

`FramesPanel` shows all Frames as tiles, four to a row or two on phones: a small picture of the Frame with what it shows and the red dot, its name, and whether it is connected. The open one has an ink outline 4px away. The favorite has a star after its name, only when there are several. The last tile adds a Frame. Below are the settings of the open one, saved as they are made: address and name, the connection, the favorite, "Show a work", how many works stay, and removing it, which asks in a box what becomes of the works.

`StarIcon` marks the favorite Frame and nothing else. The heart is for a favorite artwork.

### Settings

A page of its own on the wall, with a menu of its parts and the part that is open. The menu has rows of 65px: a name and a note, such as "Folders" and "What is art, and what is not", with the open one filled with ink. They stand in this order: Folders, Styles, tags and collections, Metadata sources, Your Frames, Curator’s model, Curator’s log, and Start over, which is always last. A part can have a level deeper in it, as the metadata sources have for each source.

- **From 1024px wide** the menu is a label of 350px at the side, and the open part a label beside it, 26px apart and up to 1180px together. Both hang from one line that never depends on what is open: the room for them is 800px high, or the wall above the ledge without 24px at both ends, in the middle of that wall. The menu has its own height. The part is at least as high, grows down from the line, and scrolls inside its label past that room. The page only scrolls in a window that is too low for the menu.
- **Under 1024px** one level shows at a time, from the top of the page, which scrolls: the menu, whose rows have a chevron then, or a part in its place. What leads straight to a part, such as "Connect a model", opens that part.
- **Going back:** the ledge always leads out of Settings, to where it was opened from: "Back to the wall", "Back to editing", or "Back to the artwork". The top of the label leads one level up (`.setup-up`), with a chevron and 44px high: "Settings", only where the menu is not beside it, or "All sources". Escape goes one level up too, and so does the browser's Back.
- **The ledge** says "Changes are saved as you make them." in the middle, or what came of the last change. Not while the open label has something to save by hand, which has a card foot then. In smaller windows that is on the ledge, and phones have no room for the way out beside it.
- **The focus** goes to the title of what opened, also when Settings itself opens, or to the first field of a new source, and on the way up back to the row that led there. Beside the menu, choosing a part leaves it on the row, so that the keyboard can go on through the menu. A page that loads takes no focus.

- **Folders** (`FoldersPanel`): a row of at least 54px for the art root, its folders, and the folders in those that are open, each 42px further in, with a chevron for a folder that has folders. The count of pictures follows the name, with "12 set by you" for works with a kind of their own, and "3 set by another folder" for works that are of another kind because they are also in another folder. At the end are three choices in one border, 38px high: "Art", "AI images", and "Other". A folder's own mark is filled with ink, and one that follows the folder around it is filled with `label-line`. On phones the choices go below the name, as wide as the row and 44px high. The list scrolls by itself from 500px on wider screens. A summary below it counts the works of art, and what is never sent to a model. Last comes a row with a check box, "Read the artist, title and year from file names" (`FileNamesRow`), with one of the user's own names as the example. The first step of the first-time setup has it too.
- **Curator's model** (`ModelPanel`): the address and the key side by side, 3 to 2, and below each other where the panel is narrower than 544px. Under them a box tells the connection (`ModelConnection`): an empty check box before there is an address, a ring that turns while it connects, a checked box once it is connected, and with an ink border and an exclamation mark what went wrong, with "Try again". The field that is wrong gets the 3px border. Then the model (`ModelPicker`): a field with a chevron that opens a list of names in rows of 44px, over what is below it, the chosen one filled with ink. It is grey and says why while there is nothing to choose. Only when the address lists no models is it a text field. "Test the model" is outlined in `swatch-line` with soft words while it is off, and the reason stands beside it.
- **Styles, tags and collections** (`ListsPanel`): three segments, "Styles", "Tags", and "Collections", above two columns that stand below each other where the panel is narrower than 608px. At the left, the names of the list in rows of 44px with their count of works, the chosen one filled with ink and "From your files" under a name that came from the files; the list scrolls from 322px (222px when narrow). Below it a field "Add a style", and the links "Start from scratch" and "Bring back the starter lists". At the right, the chosen entry: "Name", "What belongs here" (four lines), the switch "The Curator may use it" with what it means, and the link "Remove this style". Questions before a change that cannot be undone are a `note` box under the columns, with the title in bold, what changes for how many works, and two links; Cancel has the focus. An empty list says so, and the collections name a few ideas instead.
- **Start over** (`StartOverPanel`): first a row with a check box, "Also remove settings and keys", which is off. Below it "What goes" and "What stays" as two lists with lines between, beside each other from 544px wide. The settings and keys are the last line of "What stays", and of "What goes" once the box is checked. Then an outlined button. It is never filled, because starting over is not what a user mostly comes for. It asks first on a small label above the ledge (`QuestionDialog`), with "Keep everything" as the main button.

### The Curator at work

`CuratorSteps` tells what the Curator does with a work, on its own page (`NowCurating`) and in the first-time setup (`TryingWorks`). The latest four steps have a checked box, or an open one with a dash and soft words when they did not work. Below them, in bold, is what it does now, with the ring that turns, so that a step that takes minutes never looks as if it hangs. While it compares pictures, a 6px bar, "120 of 245 pictures", and a sentence on why it takes long stand under that line. From the first minute on, "Now looking at" tells for how long. On its own page the picture hangs whole, in a black frame of its own shape, in a 16:9 place up to 640px wide.

The label keeps one height while the Curator works, so that nothing around it moves: 26rem in the setup, and on the Curator's page 18rem, or 22rem on phones. The title takes what it needs and the steps get the rest. They start at the top, and once there are more than fit, what it does now stays at the bottom and the older ones fade out over the 24px below the title. Both pages keep their top in place.

**Trying the first works** (`TryingWorks`) is where most users meet the Curator. The question at the side is "Watch it work", with four lines on what it does with each work, and "Continue with all" and "Change the setup" as links; under 1024px wide the lines are left out and the links come last. Beside it are two labels, 20px apart: the work it is at, with its picture (`WorkPicture`) whole in a black frame of its own shape, centered in a square of 300px (260px under 1280px wide, 104px on phones), and how far it is. That has the count, the time left, and a strip of all the works, 12 to a row or 6 on phones, each with its part of the bar below it: filled when it is done, half when the Curator is at it, which also has an ink outline, and faded while it waits. Under "Just done" the latest work has the Curator's notes, with the two before it beside that. When the Curator stands still, a box with an ink border above both says why and what to do. Once all are done, "How did it do?" takes its place.

### Filter drawer

`FilterDrawer` rises from behind the ledge with the Filters button, or as soon as the search field is used. It is 46% of the window's height, from 330 to 424px, and the wall above it hangs lower and shows the results of every choice. Below 640px wide or high it is a sheet that covers the wall, and "Show N works" tells the result. Back closes it.

- **Tabs** stand at the left, 212px wide, and in a row at the top of a narrow sheet. Each has its number of options. A kind of filter is one entry in the list of tabs.
- **Matches** (`MatchList`) is the first tab while there are words in the search field. Each kind with a match has a column of at least 204px, side by side, or below each other on a narrow sheet: a heading with the number of matches, and up to seven rows of 42px, or 48px for touch, the largest first. "All 23" goes on to the kind's own tab. Titles have twice the room and open their artwork. Choosing an option clears the words and goes on in the list of its kind, with the keyboard back in the field.
- **Options** (`OptionList`) are rows of 44px, or 48px on a sheet: a checkbox, a cover, the name on at most two lines, and the count in the whole catalog. They fill columns of at least 244px that go on sideways, with the next one showing at the edge, or a single column that goes down. Only options near the screen are in the page. The list is one stop for Tab, and the arrow keys move inside it.
- **Covers** are 46x28px. Beside the pictures of lookup results, they are the one place where art is cropped. They load after all artwork on the wall, two at a time.
- **Favorites** stands above the collections, under a line of its own, with a heart.
- **Saved searches** have a magnifier before their count. Nothing else names the source of a collection.
- **Folders** (`FolderBrowser`) open level by level in columns side by side, and one level at a time on a narrow sheet. A folder around a selected one has a dash in its box. Everything inside a selected one has a pale tick, under "All included".
- **Actions** are text links at the top right: the order, "Save as collection", and "Clear". A question, such as the name of a collection, takes their place.
- **On-screen keyboard:** the ledge and the drawer move up above it. The Filters button does not focus the field on touch screens, so the keyboard appears only for typing.

### Words on an empty wall

`.wall-message` paints one heading (40 to 52px wall lettering), one sentence, and at most one button on the wall when no artwork hangs there: loading, a first scan with its count, an empty library, art that is arriving, no match, a failed scan, or an Artwall that cannot be reached. `WallWords` draws it, also for an artwork that cannot be shown.

### Passing frames

`PassingFrames` keeps a long wait company: the shadows of frames that are carried past the wall, behind the words on it. It shows while Artwall looks through the art for the first time, on step 1 of the first-time setup and on the empty wall, and nowhere else.

- **One frame:** every shadow is the same 16:9 frame with the same edge, and some are turned upright. Its longest side is 38% of the wall's height, or 23% on phones. Only frames cast a shadow, without a cord or anything that carries them.
- **Two rows** drift to the left: one near the wall, a stretch in 130 seconds, and a fainter, softer, and larger one further from it, in 210 seconds. Each frame tilts a little, and takes turns being sharp near the wall and soft away from it.
- **Strength:** `passing-near` and `passing-far`, 12% and 7% in daylight and 30% and 17% in the evening. Secondary text on the wall is `on-wall-passing` meanwhile, a little darker in daylight, so it keeps 4.5:1 with a shadow behind it.
- **Reduced motion:** the shadows stand still.

### Buttons and links

- **Button** (`.button`): 46px high with an ink border. Hover fills it with ink.
- **Filled** (`.button-filled`): for the one main action in view.
- **Icon** (`.button-icon`): 46px square. `IconButton` gives it an accessible name, which is also its tooltip.
- **Text link** (`.text-link`): bold and underlined. Hover thickens the line.

### Filter token

`FilterTokens` are the filters that are on, as small ink tags with a cross that takes them off. The tag is 32px high and its target 44px. They stand in the search field before the words. What does not fit is counted, as in "+3", or "5 filters" when none fits, and that lists all of them in the drawer.

### Text field

`.input-field` is 46px high with an ink border and has a visible label. `.search-field` looks the same, and holds an icon, the filter tokens, and the words.

### States

- **Focus:** a 3px outline of the current ink, 3px away. Fields use 2px with no gap.
- **Disabled:** 40% opacity. Icon buttons use `aria-disabled` at the first and last artwork or distance, so they keep the keyboard focus. "Random work" does too when nothing matches, and its tooltip then says why. "Test the model" does too, with the reason beside it.
- **Hover:** only where the pointer can hover, so touch leaves no stuck state.
- **Touch:** targets are at least 44px on touch layouts.

## Motion

Frames settle in 350ms and controls change in 150ms. Opening an artwork from the wall zooms in on it in 800ms: its frame grows from its place into the middle while the wall moves with it like a camera, so the artworks around it go off at the sides, and its label grows out of the side towards it and fades in as it comes. Open filters go down behind the ledge meanwhile, in the time that they always take, while the zoom starts from the wall as it hangs above them. A sheet uncovers the artwork as it goes. Closing zooms out the same way, a moment after the label has started to shrink back into that side and fade, to the wall at the zoom level it had; when the artwork that was open is not on that part of the wall, the wall comes back with it in the middle. Opening an artwork from its address brings its frame closer in 600ms, while its label is there to read at once. Going on to the artwork before or after slides the row along the wall in turn, in about 800ms: the label drifts the same way and fades out, then the one beside glides into the middle and the one in the middle to the side in 600ms, starting gently, and the new label drifts in and fades in as the artwork arrives. A random work is a trip along the wall in about 2.7 seconds: the wall glides until the work hangs in the middle, and then zooms in on it. It starts slowly, is fastest halfway, and slows down again, and the zoom starts as gently as the wall stopped. From another artwork it zooms out first, and all of it takes about 3 seconds, because the wall starts to glide before the zoom has quite ended. The wall glides all the way when the work is at most four screens away. Of a longer way only the first and the last part go by, hung directly after each other as one unbroken wall, so a trip takes as long on a wall of any length and nobody sees what is left out. The marker on the wall's map goes all the way meanwhile. The browser moves the plaster and the art by itself, so that they go on evenly while the page is busy, except for the moment in which the zoom before it still ends. The light on the wall stays where it is in the room. A work that is on the screen already needs no gliding. Any press on the way goes straight to the work. Opening the form makes room for it in 550ms: the artworks at both sides go off the screen while the one in the middle glides to its place beside the form. The label grows into the form as one card: its words fade out first, the fields fade in once there is room, and the buttons under it move down with its foot as they fade out. The ledge stays in front, changes at once, and can be pressed meanwhile. Closing the form does all of it the other way round. The label grows into the panel with the mats, and back, in the same way and time. The artworks at both sides stay there and make room, while the frame takes the shape of the Frame's screen and the artwork glides within it in its own shape. The panel waits up to 250ms for its mats, so that it grows to its full height at once. The lookup comes in from the right side of the screen in the same time, while the artwork and the form glide over to make room for it, and goes back there when it closes. Where it takes the form's place, it passes over the form, which fades. Stepping closer or back lets the artworks and headings glide from their old places in 350ms, while new ones fade in and those without room fade out. The filter drawer pushes the art up as it rises from behind the ledge, and lets it down again as it goes back, in 450ms each way: the artworks and the words on the wall glide to where the lower or the whole wall hangs them, starting gently, and keep pace with the drawer. The ledge stays in front and changes at once. The drawer is closed as soon as it starts to go, and opening it, closing it, or searching on the way goes on from where everything is. A sheet rises and goes in the same time, over a wall that stands still. Grouping the wall by something else, picking filters, and searching rearrange the art in 600ms: works that stay glide to their new places, passing each other, while the rest leaves past the nearest side of the screen and new works come in from there, neighbors 35ms after each other. The old headings fade out in 150ms and the new ones fade in once the art is well on its way. What hung before stays up while the new wall loads, for at most 700ms, and then makes room for the words about loading. Typing rearranges the art once it pauses for 200ms, and another change on the way goes on from where every work is. What an empty wall says fades in over 350ms, 250ms after the art starts to go, and stays up while more letters match nothing either. It fades out in 250ms as the art comes back. Notices by the ledge, and what the filter drawer and the lookup say when they find nothing or something went wrong, fade in over 350ms at once. Words about loading wait 400ms first (`appearing.css`). Another mat moves in around the artwork in 500ms. The menu grows out of the middle of its button in 200ms, from nine tenths of its size and 8px lower, and shrinks back into it in 130ms. It is closed as soon as it starts to go: presses reach what is under it, and pressing the button opens it again. In Settings the label of a part stays, and only its words move. Choosing another part has the ink in the menu glide to its row in 250ms, while the new words drift in 20px and fade in within 300ms: from below for a part further down in the menu, and from above for one further up. The foot of the label glides to its new height in the same time. Only what is drawn glides, with the buttons at the foot: the label has its new height at once, because Safari jerks words that move in a label whose height changes. A level deeper comes 44px from the right in 350ms, and the way up from the left, also between the menu and its parts where one level shows at a time. Nothing waits for that, and opening or closing Settings has no motion. The steps of the first-time setup go on in the same way: what a step sets up comes 44px from the right on the way on and from the left on the way back, while the label glides to its new height. The label hangs in the middle there, so its top glides too, with the words in it. The question beside it fades out where it was in 150ms, and then the next one fades in within 250ms. Changing the light fades the whole screen once in 400ms, like dimming a room, and the art does not change. The durations and the frame's lift are tokens that become zero under `prefers-reduced-motion`. During the first scan the shadows of passing frames drift by themselves, slowly and for as long as it lasts.

## Do's and Don'ts

### Do:
- **Do** put controls on the ledge and words on a label. What finishes the work in a card is at the foot of that card, where the window has room for cards beside each other.
- **Do** take colors from the surface instead of naming a light in a component.
- **Do** show the whole artwork, in its own shape. Only the small covers of options and pictures of results are cropped.

### Don't:
- **Don't** draw text, icons, or badges on top of the art.
- **Don't** use the red dot's color for anything but the dot.
- **Don't** round corners or add shadows that fall another way.
- **Don't** set text below 15px.
