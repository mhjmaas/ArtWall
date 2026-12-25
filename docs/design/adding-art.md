# Adding art

Part of the [design system](../../DESIGN.md), which has the tokens and the rules that hold everywhere.

"Add a picture", the plus on [the ledge](ledge-and-menu.md), opens the device's own way to choose one file, and lists only the formats that scans find. Choosing one opens the page, which has an address of its own. Closing the choice without a file changes nothing.

## Step 1, the picture

`AddingPage` hangs the picture whole on a Frame of 16:9, in the black finish, with a label that starts with "Your picture". The picture shows at once from the user's device, and is sent to Artwall meanwhile, which nothing shows.

| The picture | On the Frame | On the label |
| --- | --- | --- |
| Does not fit 16:9 | With the mat that the send panel starts with on the favorite Frame, or Shadowbox in Polar without a Frame or while its mats are not known | "Nothing is cut off. On the Frame it starts with a mat around it." |
| Does not fit, and the TV lists no mats | On black | "Nothing is cut off. Your Frame offers no mats, so the rest of its screen stays black." |
| Fits, so a crop would lose at most 2% | Without a mat, with thin black lines at two sides | "It fits the Frame, so it needs no mat." |

A picture below 1920 wide and below 1080 high gets a note on `note`: "It has 800 × 600 pixels, and the Frame shows 3,840 × 2,160. It can look soft there." It never blocks.

### Places and sizes

The Frame has the same place and size for every picture, and the label only grows at its foot. `adding.css` has the sizes.

- **Side by side**, from 1200px wide and 640px high: the Frame is 56% of the window's width, or 56% of the wall's height if that is less. The label starts at its top, 54px beside it, and is 336 to 400px wide. "Cancel" and the main button are at its foot (`CardFoot`), and the ledge has "Wall" at the left and "Step 1 of 2" in the middle.
- **Stacked**, in smaller windows: the Frame is 86% of the width, up to 720px, and the label hangs under it, up to 720px wide. "Cancel" and the main button are on the ledge, with the step between them from 360px wide.
- **A phone on its side:** the label hangs beside the Frame, 316px wide, and the buttons are on the ledge. The Frame stays in view while a long label scrolls.

### A picture that the browser cannot show

Only Safari shows a TIFF. The page finds out by trying, and not by which browser it is. A picture that is stored on its side, in another format than JPEG, waits for the preview as well, because not every browser turns it. The Frame is empty then, in `picture-loading`, and the label says "Sending your picture, 62%" above a 6px bar, and "This browser cannot show a TIFF, so Artwall makes a preview of it first." The preview then takes its place.

### Leaving

"Cancel", "Wall", Escape, and Back lead to the wall as it was, and let go of the picture. Without one, such as after a reload, the address leads to the wall.

## What is refused

It is told right after choosing, in the place of the words on the label, as an alert. The heading says what is wrong and the line under it what to do, and never in color.

| What | Heading | Under it |
| --- | --- | --- |
| HEIC or AVIF | Artwall cannot read HEIC | Save the picture as JPEG first, and choose it again. |
| No picture that Artwall reads | Artwall cannot read this file | Choose a JPEG, PNG, WebP, TIFF, GIF, or BMP. |
| Damaged, or not whole | This picture cannot be read | The file may be damaged. |
| More than 200 MB | This file has 240 MB | Artwall takes up to 200 MB. |
| More than 170 megapixels | This picture has 210 megapixels | Artwall takes up to 170. |
| Less than 500 MB would stay free | Artwall’s own disk is almost full | Make room on the disk where Artwall keeps its catalog, and try again. |
| It did not arrive | The picture did not arrive | Why, as far as the page knows |

For the first five, the name of the file follows in the soft color, the Frame is dark (`screen`), and "Choose another" is the main button. For the others the picture stays in view and "Try again" sends it again.
