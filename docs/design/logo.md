# Logo

Part of the [design system](../../DESIGN.md), which has the tokens and the rules that hold everywhere.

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
