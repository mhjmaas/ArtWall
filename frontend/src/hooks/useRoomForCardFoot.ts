import { useMediaQuery } from "./useMediaQuery";

/**
 * The window is large enough for cards beside each other. The ledge is then far from
 * them, so what finishes the work in a card stands at its foot. As in card-foot.css.
 */
export function useRoomForCardFoot(): boolean {
  return useMediaQuery("(width >= 64rem) and (height >= 40rem)");
}
