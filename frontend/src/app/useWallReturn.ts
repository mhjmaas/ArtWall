import { useRef } from "react";
import { zoomIn, zoomOut } from "@/features/detail/detailZoom";
import type { View } from "@/lib/navigation/navigationView";
import { currentLocation, wallPath, type AppLocation } from "@/lib/navigation/routing";
import { positionOf, type FilterState, type WallState } from "@/lib/wallState";

const ON_THE_WALL: Pick<AppLocation, "detail" | "sources" | "setup"> = {
  detail: null,
  sources: false,
  setup: false,
};

/**
 * Zoom in from the wall to an artwork, and out again to the wall. After going on
 * to other artworks, the wall comes back with the last one on the screen.
 */
export function useWallReturn(
  view: View,
  filters: FilterState,
  batches: WallState["batches"],
) {
  // The artwork to bring onto the screen when the wall comes back, if it is not.
  const revealRef = useRef<number | null>(null);
  // Opening waits a frame for the zoom, and a second press would open it twice.
  const openingRef = useRef(false);

  /** The artwork whose page closes for the wall at this address, if one does. */
  const leftFor = ({
    detail,
    sources,
    setup,
  }: Pick<AppLocation, "detail" | "sources" | "setup">): string | null =>
    detail || sources || setup || view.editing || view.sources || view.setup
      ? null
      : (view.detail?.artworkId ?? null);

  /** On the same wall, the artwork gone on to is where the wall comes back. */
  const reveal = (artworkId: string, wallFilters: FilterState) => {
    revealRef.current =
      view.moved && wallPath(wallFilters) === wallPath(filters)
        ? positionOf(batches, artworkId)
        : null;
  };

  /** Open an artwork from the wall, once. */
  const open = (artworkId: string, change: () => void) => {
    if (openingRef.current) {
      return;
    }
    openingRef.current = true;
    zoomIn(artworkId, () => {
      openingRef.current = false;
      change();
    });
  };

  /** Follow Back or Forward, and zoom out when it leaves an artwork for the wall. */
  const followHistory = (event: PopStateEvent, follow: () => void) => {
    const location = currentLocation();
    const left = leftFor(location);
    if (left) {
      reveal(left, location.filters);
    }
    // A swipe back has its own motion in some browsers, which already shows it.
    if (left && !event.hasUAVisualTransition) {
      zoomOut(left, follow);
    } else {
      follow();
    }
  };

  /** Close an artwork for the wall without going back in history. */
  const close = (change: () => void) => {
    const left = leftFor(ON_THE_WALL);
    if (left) {
      reveal(left, filters);
      zoomOut(left, change);
    } else {
      change();
    }
  };

  return { revealRef, open, followHistory, close };
}
