import type { Artwork } from "./api";

export type StoredShape = Pick<Artwork, "width" | "height" | "orientation">;

/** The size as seen, after EXIF orientation, or null when it is unknown. */
export function displayedSize({
  width,
  height,
  orientation,
}: StoredShape): { width: number; height: number } | null {
  if (!width || !height) {
    return null;
  }
  const rotates = orientation !== null && orientation >= 5 && orientation <= 8;
  return rotates ? { width: height, height: width } : { width, height };
}
