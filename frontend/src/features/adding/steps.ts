import { BARE_SCREEN, type ScreenView } from "@/components/FramedPicture";
import { fitsFrame } from "@/lib/artworkShape";
import { measureHung, type HungPicture } from "@/lib/hungPicture";
import type { PictureToAdd } from "./pictureToAdd";

/** The label or the form hangs beside the picture then, as in adding.css. */
export const BESIDE = "(width >= 75rem) and (height >= 40rem)";

/** Where the picture hangs beside the form now, for it to glide on from there. */
export function placeOfPicture(): HungPicture | null {
  return measureHung(document.querySelector(".adding-hung .framed-picture"));
}

/** How the Frame shows a picture while it is whole. One that fits needs no mat. */
export function wholeScreen(
  { shown }: Pick<PictureToAdd, "shown">,
  /** How it shows one that does not fit. */
  screen: ScreenView,
): ScreenView {
  return shown && fitsFrame(shown) ? BARE_SCREEN : screen;
}

/** A Frame is black, whatever hangs in it. The finish follows a hash. */
export const BLACK_FINISH = "00000000";
