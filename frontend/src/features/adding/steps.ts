/** The label or the form hangs beside the picture then, as in adding.css. */
export const BESIDE = "(width >= 75rem) and (height >= 40rem)";

/** Where the picture hangs beside the form now, for it to glide on from there. */
export function placeOfPicture(): DOMRect | null {
  const frame = document.querySelector(".adding-hung .framed-picture");
  return frame?.getBoundingClientRect() ?? null;
}

/** A Frame is black, whatever hangs in it, and so is the picture in the second step.
 * The finish follows a hash. */
export const BLACK_FINISH = "00000000";
