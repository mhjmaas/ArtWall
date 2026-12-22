import { useEffect, useRef } from "react";
import { zoomIn, zoomOut } from "@/features/detail/detailZoom";
import { inHomeAssistant } from "@/lib/navigation/homeAssistantFrame";
import type { View } from "@/lib/navigation/navigationView";
import { currentLocation, wallPath, type AppLocation } from "@/lib/navigation/routing";
import { positionOf, type HungWall } from "@/lib/wallPlaces";
import type { FilterState } from "@/lib/wallState";

const ON_THE_WALL: Pick<AppLocation, "detail" | "sources" | "setup"> = {
  detail: null,
  sources: false,
  setup: false,
};

// Every browser on an iPhone or iPad has Safari's engine too, and this vendor.
const isSafari = navigator.vendor.startsWith("Apple");

/**
 * Zoom in from the wall to an artwork, and out again to the wall. After going on
 * to other artworks, the wall comes back with the last one on the screen.
 */
export function useWallReturn(
  view: View,
  filters: FilterState,
  wall: HungWall,
) {
  // The artwork to bring onto the screen when the wall comes back, if it is not.
  const revealRef = useRef<number | null>(null);
  // Opening waits a frame for the zoom, and a second press would open it twice.
  const openingRef = useRef(false);
  const wallSeenRef = useRef(false);
  const { detail, sources, setup, curator, firstSetup } = view;
  const onWall = !detail && !sources && !setup && !curator && !firstSetup;
  const wallShows = onWall && wall.batches.size > 0;
  useEffect(() => {
    if (wallShows) {
      wallSeenRef.current = true;
    }
  }, [wallShows]);

  /** Where the open artwork hangs, in the section that it was opened in. */
  const placeOf = (artworkId: string) =>
    positionOf(wall, { artworkId, section: detail?.section });

  /** In a frame, Safari leaves the page empty until it is resized after a zoom out
   * to a wall that it did not show before. The wall then comes at once. */
  const leave = (artworkId: string, change: () => void) => {
    if (inHomeAssistant && isSafari && !wallSeenRef.current) {
      change();
    } else {
      zoomOut(artworkId, placeOf(artworkId), change);
    }
  };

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
        ? placeOf(artworkId)
        : null;
  };

  /** Open an artwork from the wall, once. */
  const open = (
    artworkId: string,
    position: number | null,
    change: () => void,
  ) => {
    if (openingRef.current) {
      return;
    }
    openingRef.current = true;
    zoomIn(artworkId, position, () => {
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
      leave(left, follow);
    } else {
      follow();
    }
  };

  /** Close an artwork for the wall without going back in history. */
  const close = (change: () => void) => {
    const left = leftFor(ON_THE_WALL);
    if (left) {
      reveal(left, filters);
      leave(left, change);
    } else {
      change();
    }
  };

  return { revealRef, open, followHistory, close };
}
