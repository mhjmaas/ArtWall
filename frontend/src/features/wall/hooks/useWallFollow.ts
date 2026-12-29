import { useEffect, useRef } from "react";
import { flushSync } from "react-dom";
import { passingX } from "@/features/wall/lib/hang";
import type { WallScroll } from "./useWallScroll";

// The wall is this much of the way closer after as many milliseconds, whatever the
// screen's frame rate is: about two thirds.
const EASE_MS = 90;
// It never stays further behind than this share of the screen. A long wall is many
// screens for each pixel of the map, and nobody could see them all go by.
const FURTHEST = 0.75;
// From here on it is there.
const NEAR = 0.5;

interface Follow {
  /** Where to go, which changes with each move of the hand. */
  position: number;
  /** Where the wall is, because the browser may round what it scrolls to. */
  exact: number;
  /** Where this last scrolled to. */
  placed: number;
  frame: number;
  time: number;
}

/**
 * Have the wall go after a drag along the map. The marker on the map is where the hand is,
 * and the wall catches up with it and comes to a gentle stop.
 */
export function useWallFollow(scroll: WallScroll) {
  // Rendering the wall on the way gives it new handlers.
  const scrollRef = useRef(scroll);
  scrollRef.current = scroll;
  const followRef = useRef<Follow | null>(null);

  const stop = () => {
    const { current } = followRef;
    if (current) {
      cancelAnimationFrame(current.frame);
      followRef.current = null;
      scrollRef.current.position.lead(null);
    }
  };

  const step = (now: number) => {
    const follow = followRef.current;
    const { hang, scroller, origin } = scrollRef.current;
    // A wheel or a key that moves the wall after the drag takes over.
    if (
      !follow ||
      !hang ||
      !scroller ||
      Math.abs(scroller.scrollLeft - follow.placed) > 1
    ) {
      stop();
      return;
    }
    const screen = scroller.clientWidth;
    const target = passingX(hang, follow.position, screen);
    const furthest = FURTHEST * screen;
    const behind = target - follow.exact;
    if (Math.abs(behind) < NEAR) {
      const { position } = follow;
      stop();
      scrollRef.current.moveTo(target);
      // Several artworks are there, and the marker stays where the hand let go.
      scrollRef.current.position.set(position);
      return;
    }
    const left =
      Math.max(-furthest, Math.min(furthest, behind)) *
      Math.exp(-(now - follow.time) / EASE_MS);
    follow.time = now;
    follow.exact = target - left;
    if (Math.abs(behind) > furthest) {
      // What hangs there is not on the page yet.
      flushSync(() => scrollRef.current.moveTo(follow.exact));
    } else {
      scroller.scrollLeft = follow.exact - origin;
    }
    follow.placed = scroller.scrollLeft;
    follow.frame = requestAnimationFrame(step);
  };

  const follow = (position: number) => {
    const { scroller, origin, position: marker } = scrollRef.current;
    if (!scroller) {
      return;
    }
    if (followRef.current) {
      followRef.current.position = position;
    } else {
      followRef.current = {
        position,
        exact: origin + scroller.scrollLeft,
        placed: scroller.scrollLeft,
        frame: requestAnimationFrame(step),
        time: performance.now(),
      };
    }
    marker.lead(position);
  };

  useEffect(() => stop, []);
  return { follow, stop };
}
