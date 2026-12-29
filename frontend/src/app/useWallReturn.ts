import { useEffect, useRef } from "react";
import {
  zoomIn,
  zoomOut,
  zoomOutUnplaced,
  type Zoom,
} from "@/features/detail/detailZoom";
import { turnPage } from "./pageTurn";
import { inHomeAssistant } from "@/lib/navigation/homeAssistantFrame";
import { centered, pageOf, type View } from "@/lib/navigation/navigationView";
import {
  wallPath,
  type AppLocation,
} from "@/lib/navigation/routing";
import { positionOf, type HungWall } from "@/lib/wallPlaces";
import type { FilterState } from "@/lib/wallState";

// Every browser on an iPhone or iPad has Safari's engine too, and this vendor.
const isSafari = navigator.vendor.startsWith("Apple");

/**
 * Zoom in from the wall to an artwork, and out again to the wall. After going on
 * to other artworks, the wall comes back with the last one on the screen. Between other
 * pages, what hangs on the one makes room for what is on the next.
 */
export function useWallReturn(
  view: View,
  filters: FilterState,
  wall: HungWall,
) {
  // The artwork to bring onto the screen when the wall comes back, if it is not.
  const revealRef = useRef<number | null>(null);
  // The page changes a frame after the press, and a second one would do it twice.
  const changingRef = useRef(false);
  const wallSeenRef = useRef(false);
  const { detail } = view;
  const page = pageOf(view);
  const wallShows = page === "wall" && wall.batches.size > 0;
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

  /** The artwork whose page closes when the wall comes next. A form with its details has
   * no zoom, and nobody would see one behind Settings. */
  const left =
    page === "artwork" && !view.editing ? (detail?.artworkId ?? null) : null;

  /** Do something that changes the page a moment later, once. */
  const once = (start: (change: () => void) => void, change: () => void) => {
    if (changingRef.current) {
      return;
    }
    changingRef.current = true;
    start(() => {
      changingRef.current = false;
      change();
    });
  };

  /** Change to the wall from something that has no place on it. */
  const toWall = (change: () => void) => {
    if (!canZoomOut()) {
      change();
    } else if (page === "adding" || left) {
      zoomOutUnplaced(change);
    } else {
      turnPage(change, page === "first-setup" ? "first-art" : "usual");
    }
  };

  /** Open another page than the wall, once. */
  const turn = (change: () => void) => once(turnPage, change);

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
    if (changingRef.current) {
      return Promise.resolve();
    }
    if (atOnce) {
      change();
      return Promise.resolve();
    }
    changingRef.current = true;
    return zoomIn(artworkId, position, () => {
      changingRef.current = false;
      change();
    }).finished;
  };

  /** Follow Back or Forward, with the motion between the page that shows and the next. */
  const followHistory = (
    event: PopStateEvent,
    location: AppLocation,
    follow: () => void,
  ) => {
    const next = pageOf(location);
    if (left && next === "wall") {
      reveal(left, location.filters);
    }
    // A swipe back has its own motion in some browsers, which already shows it.
    if (event.hasUAVisualTransition || next === page) {
      follow();
    } else if (next !== "wall") {
      turnPage(follow);
    } else if (left) {
      leave(left, follow);
    } else {
      toWall(follow);
    }
  };

  /** Close what is open for the wall, without going back in history. */
  const close = (change: () => void) => {
    if (left) {
      reveal(left, filters);
      leave(left, change);
    } else {
      closeUnplaced(change);
    }
  };

  /** The same for what does not hang on the wall, also when it is an artwork. */
  const closeUnplaced = (change: () => void) => once(toWall, change);

  return {
    revealRef,
    wayOut,
    open,
    turn,
    leave,
    followHistory,
    close,
    closeUnplaced,
  };
}
