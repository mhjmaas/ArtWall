# The ledge and the menu

Part of the [design system](../../DESIGN.md), which has the tokens and the rules that hold everywhere.

## Ledge

`.ledge` holds controls. Under the wall it is 76px high, or 72px on phones, with the logo, the search field, and the Filters button from the left. Phones leave the logo out. The filter drawer opens above it. While it is open, the Filters button, the map, and the icon buttons make room for one filled button that counts the matches, "Show 3,902 works", and closes the drawer. The ledge is 72px high then, with a line instead of its lip.

Under the detail page it holds the way back to the wall on the left, and the arrows to the previous and next artwork in the middle with the position between them, such as "12 of 745", or "Harbours and Boats, 12 of 1,276" where works hang in several sections. Phones leave the position out. After a work changed, a step to it waits until the wall has loaded again, for at most 5 seconds. Meanwhile a ring turns in the place of its arrow, and screen readers hear "Waiting for the wall…". Any other step, and anything that opens over the work, ends the wait. "Random work" stands at the right end: in words from 1200px wide, as an icon on tablets, and not on phones, where the wall offers it. The actions for the artwork, Favorite and Send to Frame, join on the right before it while the label hangs below the artwork, with Favorite as its heart alone, and otherwise hang under the label.

The wall map fills the rest of the ledge from 900px wide. It has the section's path and the position, such as "47,781 of 80,214", above a strip with one segment for each section, sized by its works and 2px apart. Sections under 1/80 of the wall are drawn together. The current section is darker, and the red marker is at the position. Pointing at another part previews that section's path and the position under the pointer; leaving the map brings back the current section. The preview does not move the wall until it is pressed. By tag or collection, where works hang more than once, the position counts within the section: "214 of 1,276". An invisible range input over the strip takes the pointer and the keyboard: arrows go one artwork on, Page Up and Page Down one section, or a tenth of a wall that is a single section. On narrower screens the headings are enough.

Icon buttons stand together at the end of the ledge (`.wall-tools`): "Step closer" and "Step back", where the distance can change, "Random work", "Add a picture", a plus that opens the device's own way to choose a file, and last "Menu", three dots that open the menu on every screen. From 640px wide there is room for five. A wall without any artwork has only the plus and the menu there. On phones and on low walls the menu stands alone. It then has "Add a picture" near its top, and "Open a random work" follows.

In the page the ledge comes before the wall, so the keyboard reaches its controls without passing every artwork.

While the Curator works, `CuratingChip` stands before the icon buttons from 1280px wide: a button that tells how far it is, such as "Curating, 20%", "Curator paused", or "Curator stopped", and opens its page. While [translating leads](curator.md#translating-works), it says "Translating, 17%", or only "Translating" for a work or a few that a user asked for.

## Card foot

On a large screen the ends of the ledge are far from the card that the user works in. So what finishes that work stands at the foot of the card (`CardFoot`), and the ledge is only for getting around. The foot stays in view while the card scrolls, behind a thin line on the card's own ground. From the left it has what changed, the way out, and the main button last. It is there from 1024px wide and 640px high, and for the edit form and for adding a picture from 1200px, where those are beside the picture. In Settings it is only there while something is not saved, because everything else is saved as it is made. In smaller windows, and so on phones and most tablets, the same controls are on the ledge.

The steps of the first-time setup have "Back" at the left of their foot, and "Skip for now" or "Next" at the right, with the number of the step on the ledge. The folders have "Skip for now" only while there is no art. The logo is painted in the corner of the wall then, and the words keep clear of it. In smaller windows it is at the left end of the ledge on the first step, where "Back" is on the others. On pages with cards in the middle (`.cards-ledge`), what is on the ledge starts and ends in line with the cards, so that "Back to the wall" is right below them. Where the logo on the ledge needs that space, below 1388px wide, the way back starts after it.

## Menu

`WallMenu` holds what is needed now and then, on a label that rises 12px above the end of the ledge: 340px wide, or as wide as a phone. It stands on its foot, so what comes and goes is at the top and the rest keeps its place. Escape, the button, and a press beside it close it, and the keyboard returns to the button. A press on the wall then does nothing else. Going on to another control closes it too. Its button is filled with ink while it is open.

From top to bottom:

- **Finish setting up** (`FinishSettingUp`), only until the first-time setup is finished: a bar of ink from side to side, 54px high, with the red dot and a chevron.
- **Back to the start**, a text link at the top left, where a way back is expected. It is quieter than the buttons under it, and what is under it keeps its place when it is not there. Only phones have it, whose ledge has no logo, and only once the painted logo is off the screen. It closes the menu, and does the same as the logo.
- **Add a picture** and **Open a random work**, each as wide as the menu and only where the ledge has no room for them. "Add a picture" closes the menu, and does the same as the plus.
- **Group the wall by:** "Folder", "Style", "Artist", "Year", "Tag", and "Collection", as `.segments` in two rows of three. The wall starts over with the new groups while the menu stays open. The choice is remembered on the device. While filters make the groups, "Your filters make the groups now." stands under it.
- **Appearance:** "Light", "Dark", and "Auto", beside their name. Auto follows the device and is on until another is chosen. The choice is remembered on the device. Light and Dark are what a user calls daylight and evening.
- **Rows** from side to side, at least 60px high, each under a line in `label-line`: a name in bold and a soft line of 15px under it. A row that leads to a page is a link as a whole (`MenuLink`), with a chevron at the end and a pale ground on hover. What is wrong stands in ink and 600 in the soft line's place.
  - **Curator** (`CuratorMenuRow`) leads to its page. The line tells what it does: "Working, about 4 days left", "Paused", "The model does not answer", or "Up to date, with qwen3-vl-8b". While it translates, that is "Translating, about 5 days left", with the works of the order below the bar. While there is a queue to go through, a 6px bar and "14,920 of 73,480 works" stand under it, with "Pause", "Continue", or "Try again" as a text link beside them, or below them where it would leave them less than 11rem. The bar is fainter while the Curator stands still. With filters on, "Curate these 12 works" is a text link below, unless nothing matches. For everything, the Curator's page has "Curate again" on its ledge once it is done, and until then the text link "Curate everything again" in its card (`QueueProgress`). Both ask about all art, whatever filters are on.
  - **The number of works** (`CatalogStatus`), with "Checked 12 minutes ago". At the end is an arrow that goes round, 44px, for "Rescan art". It is small because Artwall mostly notices changes by itself. While a scan runs, a ring that turns takes its place and the line counts the works so far. When a rescan is needed, the line says why and the arrow becomes the text link "Rescan", which goes below the line where it leaves less than 12rem beside it. It is one button in all its forms, so it keeps the focus. A running or failed scan shows on the wall too. Below, only while works or copies are missing, a line says how many of both, with "Remove for good" as a text link. It asks first (`QuestionDialog`), and Escape then goes back to the menu.
  - **Settings** leads to the page of that name. The metadata sources are reached from there.

On a phone on its side the rows stand beside the choices, and from 800px wide those stand in two columns too, so that all of it fits.

`.segments` are a few choices of which one is on, side by side in one border, 44px high. The chosen one is filled with ink.

`.button-badge` on the menu's button is a 16px square of ink with an exclamation mark, at its top right corner. It means "The catalog may be out of date", which is also the button's description. Changes that are cataloged within 10 seconds never show it, so it does not flicker.
