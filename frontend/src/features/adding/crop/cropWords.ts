/** What the label says of a crop, as the names of its messages. */

import { isWidest, partSize, type Crop, type Size } from "./geometry";
import type { CropWords } from "./messages";

type Left = keyof CropWords["left"];

const SHARES: readonly [number, Left][] = [
  [1 / 10, "tenth"],
  [1 / 5, "fifth"],
  [1 / 4, "quarter"],
  [1 / 3, "third"],
  [2 / 5, "twoFifths"],
  [1 / 2, "half"],
  [3 / 5, "threeFifths"],
  [2 / 3, "twoThirds"],
  [3 / 4, "threeQuarters"],
  [4 / 5, "fourFifths"],
  [9 / 10, "nineTenths"],
];

/** Tell how much of the picture is left. */
export function leftOf(size: Size, crop: Crop): Left {
  const part = partSize(size, crop.zoom);
  const share = part.width * part.height;
  if (share > 0.985) {
    return "all";
  }
  if (share > 0.94) {
    return "nearlyAll";
  }
  if (share < 0.075) {
    return "little";
  }
  const [, nearest] = SHARES.reduce((nearest, next) =>
    Math.abs(next[0] - share) < Math.abs(nearest[0] - share) ? next : nearest,
  );
  return nearest;
}

/** Tell what the user can do next. */
export function hintOf(size: Size, crop: Crop): keyof CropWords["hint"] {
  if (!isWidest(crop)) {
    return "move";
  }
  const part = partSize(size, 1);
  if (part.height < 0.995) {
    return "upOrDown";
  }
  return part.width < 0.995 ? "leftOrRight" : "zoomIn";
}
