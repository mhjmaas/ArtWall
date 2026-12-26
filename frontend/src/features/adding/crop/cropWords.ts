/** What the label says of a crop. */

import { isWidest, partSize, type Crop, type Size } from "./geometry";

const SHARES: readonly [number, string][] = [
  [1 / 10, "Only a tenth"],
  [1 / 5, "Only a fifth"],
  [1 / 4, "Only a quarter"],
  [1 / 3, "Only a third"],
  [2 / 5, "Two fifths"],
  [1 / 2, "Half"],
  [3 / 5, "Three fifths"],
  [2 / 3, "Two thirds"],
  [3 / 4, "Three quarters"],
  [4 / 5, "Four fifths"],
  [9 / 10, "Nine tenths"],
];

/** Say how much of the picture is left. */
export function leftWords(size: Size, crop: Crop): string {
  const part = partSize(size, crop.zoom);
  const share = part.width * part.height;
  let words = "Only a small part";
  if (share > 0.985) {
    words = "All";
  } else if (share > 0.94) {
    words = "Nearly all";
  } else if (share >= 0.075) {
    [, words] = SHARES.reduce((nearest, next) =>
      Math.abs(next[0] - share) < Math.abs(nearest[0] - share) ? next : nearest,
    );
  }
  return `${words} of the picture is left.`;
}

/** Say what the user can do next. */
export function hintWords(size: Size, crop: Crop): string {
  if (!isWidest(crop)) {
    return "Drag the picture to move it.";
  }
  const part = partSize(size, 1);
  if (part.height < 0.995) {
    return "Drag the picture up or down, or zoom in.";
  }
  return part.width < 0.995
    ? "Drag the picture left or right, or zoom in."
    : "Zoom in to crop it closer.";
}
