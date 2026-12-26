import type { Artwork } from "./api";

export type StoredShape = Pick<Artwork, "width" | "height" | "orientation">;

/** The shape of the Frame. */
export const SCREEN_RATIO = 16 / 9;
/** A crop to 16:9 loses at most this share of a picture that still fits. */
const FITS_LOSS = 0.02;

/** Whether a picture fills the Frame without a mat. The server decides the same for
 * artwork, in backend/src/artwall/sending/frames/starting_mat.py. */
export function fitsFrame(size: { width: number; height: number }): boolean {
  const ratio = size.width / size.height;
  return 1 - Math.min(ratio / SCREEN_RATIO, SCREEN_RATIO / ratio) <= FITS_LOSS;
}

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
