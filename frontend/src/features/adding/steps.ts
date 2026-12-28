import { BARE_SCREEN, type ScreenView } from "@/components/FramedPicture";
import { fitsFrame } from "@/lib/artworkShape";
import type { Size } from "@/features/adding/crop/geometry";
import type { PictureToAdd } from "./pictureToAdd";

/** The label or the form hangs beside the picture then, as in adding.css. */
export const BESIDE = "(width >= 75rem) and (height >= 40rem)";

/** How the Frame shows a picture while it is whole. One that fits needs no mat. */
export function wholeScreen(
  { shown }: Pick<PictureToAdd, "shown">,
  /** How it shows one that does not fit. */
  screen: ScreenView,
): ScreenView {
  return shown && fitsFrame(shown) ? BARE_SCREEN : screen;
}

/** Whether a picture has too few pixels both ways to be sharp on a Frame. */
export const isSoft = ({ width, height }: Size) =>
  width < 1920 && height < 1080;

/** A Frame is black, whatever hangs in it. The finish follows a hash. */
export const BLACK_FINISH = "00000000";
