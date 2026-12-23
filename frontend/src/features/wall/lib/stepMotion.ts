import { flushSync } from "react-dom";
import {
  AT_REST,
  EASE_SETTLE,
  endMotions,
  isOnScreen,
  keepsStill,
  moveHung,
  shownAt,
} from "./hangMotion";

// As --duration-lift.
const TIMING = { duration: 350, easing: EASE_SETTLE };

/** Hang the wall again, and let the artworks that stay glide from their old places. */
export function animateStep(wall: HTMLElement, hangAgain: () => void): void {
  if (keepsStill()) {
    hangAgain();
    return;
  }
  const places = () => [...wall.querySelectorAll<HTMLElement>("a")];
  // Taken from the glide when the step before is still going on.
  const before = new Map(
    places().map((place) => [place, place.getBoundingClientRect()]),
  );
  for (const place of before.keys()) {
    endMotions(place);
  }
  flushSync(hangAgain);

  const moves = places().map((place) => ({
    place,
    from: before.get(place),
    to: place.getBoundingClientRect(),
  }));
  for (const { place, from, to } of moves) {
    if (!isOnScreen(to) && !(from && isOnScreen(from))) {
      continue;
    }
    moveHung(
      place,
      from
        ? [shownAt({ place: to, frame: to }, from), AT_REST]
        : [{ opacity: 0 }, { opacity: 1 }],
      TIMING,
    );
  }
}
