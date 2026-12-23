import { displayedSize, type StoredShape } from "./artworkShape";

/** The two thumbnails that the server makes of an artwork. */
export type ThumbnailSize = "small" | "large";

// The longest edge of a small one, as thumbnails/store.py makes it.
const SMALL_EDGE = 640;
// A small one may be enlarged this much on a high-density screen, where it does not
// show. A large one always has been, in a large place on a large window.
const ENLARGED = 1.25;

/** Choose the thumbnail that is sharp enough for an artwork in its frame, which is
 * fitted in a place. Everything is in CSS pixels. */
export function sizeInPlace(
  artwork: StoredShape,
  place: { width: number; height: number },
  frameWidth: number,
): ThumbnailSize {
  const box = {
    width: place.width - 2 * frameWidth,
    height: place.height - 2 * frameWidth,
  };
  const { width, height } = displayedSize(artwork) ?? box;
  const scale = Math.min(box.width / width, box.height / height);
  const density = window.devicePixelRatio;
  const longestEdge = Math.max(width, height) * scale * density;
  return longestEdge <= SMALL_EDGE * (density >= 2 ? ENLARGED : 1)
    ? "small"
    : "large";
}

/** The address of one size, from that of an artwork's thumbnail. */
export function sizedAddress(address: string, size: ThumbnailSize): string {
  return size === "large" ? address : `${address}&size=${size}`;
}
