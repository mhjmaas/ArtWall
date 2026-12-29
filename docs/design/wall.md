# The wall

Part of the [design system](../../DESIGN.md), which has the tokens and the rules that hold everywhere.

## The hang

`frontend/src/features/wall/lib/hang.ts` works out every place from an artwork's position in the Active result set and the size of the wall, never from loaded artwork. The sizes of the sections count too. Artwork hangs in groups that repeat along the wall and start over in each section (`frontend/src/lib/hangGroups.ts`). A large place is two small places and a gap wide, and spans two rows.

| Wall height | Rows | Gap |
| --- | ---: | ---: |
| under 470px | 2 | 30px |
| under 660px | 3 | 34px |
| under 960px | 4 | 34px |
| 960px and up | 5 | 24px |

## Distance

"Step closer" and "Step back" on the ledge hang from 2 to 6 rows instead. The chosen number of rows is remembered on the device and stays the same when the window changes. Until then the table applies. Phones keep their one layout, also on their side (a wall under 470px high), and have no such buttons.

- **Closest**, 2 rows: a label hangs 14px below every frame. Artworks are 64px apart and rows 96px, and groups all hang at the same height.
- **Furthest**, 6 rows: the gap is 24px, as with 5 rows.
- While the filter drawer makes the wall lower, it hangs what the table says for that height, but never more rows than were chosen. The choice itself stays, and comes back with the height.
- A place is at most as wide as the screen less 24px on either side. Where a large place would be wider, only groups without one hang.
- The artwork nearest to the middle of the screen stays in view, unless the wall is at its start. Until the wall is scrolled, every step keeps that same artwork.

Between groups the gap is 1.2 times as wide, and groups hang up to 1.6% of the wall's height higher or lower, so the wall never reads as a grid. Below 640px wide, a group is 82% of the screen (at most 420px), so the next one shows at the edge, and the gap is 14px.

A last group with fewer artworks than places is as high as what hangs in it, in the middle of the wall.

## Sections

A heading stands before the first artwork of its section, in the middle of the wall's height: the name in wall lettering (8.8% of the wall's height, from 44 to 78px, and 44px on phones), and under it the parent folders and the number of works (600, 1.125rem). Of two groups with one name, such as two tags "haven", the name in another language stands 2px below the name in the same small letters, before the rest: "harbour". Artwork directly in the art root has no heading. When the wall is grouped by something else, the name is that style, artist, year, tag, or collection, without a path. A search and filters that do not make the groups follow in the same line as the path, such as "in Seascapes, matching “boats”", worded in `wallSections.ts`. They are the heading of artwork directly in the art root then.

- **Width:** as wide as its words, at most 520px or 70% of the screen. `headingFit.ts` measures them once the fonts have loaded. A longer name wraps, and shrinks to no less than 24px when it takes more than three lines.
- **Small sections**, under 8 works: 55% of that size and at most 300px wide, with the path wrapped at 150px, so that many small folders still read as a wall of art.
- **Space:** 40px after a heading (22px on phones), and 70px more than between groups after a section (30px on phones).

Only groups within a screen's width of the window are in the page. A place whose artwork is still loading shows an empty frame.

## Framed picture

`FramedPicture` draws an artwork in its frame and fits it into the place its class name sizes.

- **Frames:** black ash, walnut, oak, and white. The artwork's content hash chooses, so an artwork keeps its frame wherever it hangs. Half of all frames are black, a fifth each walnut and oak, and a tenth white.
- **Thickness:** 2% of the place's width, from 3 to 9px. On the wall every frame is as thick as a small one. On the detail page it is 0.95% of the width, from 5 to 11px.
- **Sharpness:** a thumbnail is 1280px on the longest edge, enough for a large place on a high-density screen, or 640px where the picture takes up fewer pixels than that. On a high-density screen it may be enlarged by a quarter, as a large one is in the largest places. `thumbnailSize.ts` decides. The detail page shows the original, and large thumbnails for its neighbors.
- **Loading:** a calm solid color with no text or motion, or the large thumbnail of the same artwork while its original loads. Where only one size is there yet, it shows until the other one takes its place, so a frame that had a picture is never empty.
- **Unavailable:** "Picture unavailable" on a pale ground, in a 16:9 frame so the words fit.
- **Hover and focus:** inside a link or button the frame lifts 3px and its shadow grows.

## Labels and notices on the wall

On the wall, `HangingLabel` shows the title and artist under an artwork that is pointed at or focused, and stays inside the screen. At the closest distance every artwork has one, at most as wide as its place, and pointing adds no other. `.wall-notice` is a small label by the ledge for changes in the art folder, a running scan, or an error while artwork hangs, whose button goes below the words where it leaves less than 12rem beside it. For changes it keeps the same words from the first one until they are on the wall, because the scan itself is often too short to read. It also tells why an open artwork closed by itself, for 12 seconds, and as long "Artwall adds one picture at a time. Drop just one."

## Words on an empty wall

`.wall-message` paints one heading (40 to 52px wall lettering), one sentence, and at most one button, and in an empty library the link "Rescan art" beside it, on the wall when no artwork hangs there: loading, a first scan with its count, an empty library, art that is arriving, no match, a failed scan, or an Artwall that cannot be reached. `WallWords` draws it, also for an artwork that cannot be shown.

In an empty library it says "This wall is still empty", and "Add your first picture here, or copy art into your art folder. Artwall notices that by itself." "Add a picture" is the main button, filled with ink.

## Passing frames

`PassingFrames` keeps a long wait company: the shadows of frames that are carried past the wall, behind the words on it. It shows while Artwall looks through the art for the first time, with the folders of the first-time setup and on the empty wall, and nowhere else.

- **One frame:** every shadow is the same 16:9 frame with the same edge, and some are turned upright. Its longest side is 38% of the wall's height, or 23% on phones. Only frames cast a shadow, without a cord or anything that carries them.
- **Two rows** drift to the left: one near the wall, a stretch in 130 seconds, and a fainter, softer, and larger one further from it, in 210 seconds. Each frame tilts a little, and takes turns being sharp near the wall and soft away from it.
- **Strength:** `passing-near` and `passing-far`, 12% and 7% in daylight and 30% and 17% in the evening. Secondary text on the wall is `on-wall-passing` meanwhile, a little darker in daylight, so it keeps 4.5:1 with a shadow behind it.
- **Reduced motion:** the shadows stand still.
