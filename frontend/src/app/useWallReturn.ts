import { useEffect, useRef } from "react";
import {
  zoomIn,
  zoomOut,
  zoomOutOfAdding,
  type Zoom,
} from "@/features/detail/detailZoom";
import { inHomeAssistant } from "@/lib/navigation/homeAssistantFrame";
import { centered, type View } from "@/lib/navigation/navigationView";
import {
  currentLocation,
  isWall,
  wallPath,
  type AppLocation,
} from "@/lib/navigation/routing";
import { positionOf, type HungWall } from "@/lib/wallPlaces";
import type { FilterState } from "@/lib/wallState";

const ON_THE_WALL: Pick<AppLocation, "detail" | "setup"> = {
  detail: null,
  setup: null,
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
  const { detail, setup, curator, firstSetup, adding } = view;
  const onWall = !detail && !setup && !curator && !firstSetup && !adding;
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
   * to a wall that it did not show before. */
  const canZoomOut = () =>
    !inHomeAssistant || !isSafari || wallSeenRef.current;

  /** Leave an artwork for the wall, which comes at once where it cannot zoom. */
  const leave = (artworkId: string, change: () => void) => {
    if (!canZoomOut()) {
      change();
    } else {
      zoomOut(artworkId, placeOf(artworkId), change);
    }
  };

  /** The artwork whose page closes for the wall at this address, if one does. */
  const leftFor = ({
    detail,
    setup,
  }: Pick<AppLocation, "detail" | "setup">): string | null =>
    detail || setup || view.editing || view.setup
      ? null
      : (view.detail?.artworkId ?? null);

  /** Leave a picture that was not added for the wall. */
  const leaveAdding = (change: () => void) => {
    // Nobody would see it move behind Settings.
    if (view.setup || !canZoomOut()) {
      change();
    } else {
      zoomOutOfAdding(change);
    }
  };

  /** On the same wall, the artwork gone on to is where the wall comes back. */
  const reveal = (artworkId: string, wallFilters: FilterState) => {
    revealRef.current =
      view.moved && wallPath(wallFilters) === wallPath(filters)
        ? placeOf(artworkId)
        : null;
  };

  /** The way out to the wall from the open artwork, before a trip along it to another
   * one or before it hangs something else, or null when the wall cannot show where it hangs. */
  const wayOut = () => {
    const artworkId = view.detail?.artworkId;
    const place = artworkId ? placeOf(artworkId) : null;
    if (!artworkId || place === null || !canZoomOut()) {
      return null;
    }
    return {
      anchor: centered(artworkId, place, view.detail?.section),
      zoomOut: (change: () => void): Zoom => zoomOut(artworkId, place, change),
    };
  };

  /** Open an artwork from the wall, once. Resolves when nothing moves any more. */
  const open = (
    artworkId: string,
    position: number | null,
    change: () => void,
    atOnce = false,
  ): Promise<unknown> => {
    if (openingRef.current) {
      return Promise.resolve();
    }
    if (atOnce) {
      change();
      return Promise.resolve();
    }
    openingRef.current = true;
    return zoomIn(artworkId, position, () => {
      openingRef.current = false;
      change();
    }).finished;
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
    } else if (adding && isWall(location) && !event.hasUAVisualTransition) {
      leaveAdding(follow);
    } else {
      follow();
    }
  };

  /** Close an artwork, or a picture that was not added, for the wall without going back
   * in history. */
  const close = (change: () => void) => {
    const left = leftFor(ON_THE_WALL);
    if (left) {
      reveal(left, filters);
      leave(left, change);
    } else if (adding) {
      leaveAdding(change);
    } else {
      change();
    }
  };

  return { revealRef, wayOut, open, leave, followHistory, close };
}
