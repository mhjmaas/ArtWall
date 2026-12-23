/** The logo, painted at the start of the wall above the first heading. */

import { PHONE_WIDTH, type Place, type WallSize } from "@/lib/hangGroups";
import type { HeadingFit } from "@/lib/headingFit";

// As in logo.css, where the corner of other pages has the same logo.
const HEIGHT = 84;
const PHONE_HEIGHT = 56;
// As in logo.svg.
const RATIO = 666.7 / 486.3;
/** The two l's, as a share of its width. As much stays free around it. */
const FREE_SPACE = 0.18;

/** Paint the logo at the start of a wall, or return null where the first heading, in
 * the middle of the wall's height, leaves no room above it. */
export function fitLogo(
  wall: WallSize,
  x: number,
  y: number,
  heading: HeadingFit | null,
): Place | null {
  const height = wall.width < PHONE_WIDTH ? PHONE_HEIGHT : HEIGHT;
  const width = Math.ceil(height * RATIO);
  const end = heading ? (wall.height - heading.height) / 2 : wall.height;
  return y + height + FREE_SPACE * width <= end ? { x, y, width, height } : null;
}
