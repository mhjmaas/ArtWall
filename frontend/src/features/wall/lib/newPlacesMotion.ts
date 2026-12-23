/**
 * The same art hangs in other places: closer by, further away, or on a wall that the
 * filter drawer makes lower.
 */

import { flushSync } from "react-dom";
import {
  AT_REST,
  EASE_SETTLE,
  endMotions,
  isOnScreen,
  motionsOf,
  moveHung,
  shownAt,
} from "./hangMotion";
import { copyAt, drawAtOnce, fadeOut, HEADING, matchFrames } from "./standIns";
import type { MotionTiming } from "@/lib/motion";

// The words on the wall move along with the art.
const HUNG = `.wall-scroller :is(a, .${HEADING}), .wall-message, .wall-notice`;

// What is new comes once the art is well on its way, to be in front of it only
// shortly. As shares of the whole motion.
const FADE_IN = 0.5;
const FADE_IN_DELAY = 0.35;

/** A hung element before the wall hangs again. */
interface Start {
  hung: HTMLElement;
  box: DOMRect;
  /** Less than 1 while it is still fading in. */
  opacity: number;
  /** It was on its way already. */
  moving: boolean;
}

function hungOn(page: HTMLElement): HTMLElement[] {
  return [...page.querySelectorAll<HTMLElement>(HUNG)];
}

/** What stays the same about a hung element, whose own node may be replaced on another
 * hang. An empty place has nothing but its node. */
function identityOf(hung: HTMLElement): string | HTMLElement {
  const { place, section } = hung.dataset;
  if (section !== undefined) {
    return `section ${section}`;
  }
  return place ?? (hung.textContent || hung);
}

/** Show a hung element as if it were still where it was. */
function startingAt(hung: HTMLElement, from: DOMRect, to: DOMRect): Keyframe {
  if (hung.matches("a")) {
    return shownAt({ place: to, frame: to }, from);
  }
  // Words keep their size. Most hang in the middle of a box as high as the wall.
  const x = from.left - to.left;
  const y = (from.top + from.bottom - to.top - to.bottom) / 2;
  return { transformOrigin: "0 0", transform: `translate(${x}px, ${y}px)` };
}

function isSameBox(one: DOMRect, other: DOMRect): boolean {
  return (["left", "top", "width", "height"] as const).every(
    (side) => Math.abs(one[side] - other[side]) < 0.5,
  );
}

function fadeIn(hung: HTMLElement, { duration }: MotionTiming): void {
  moveHung(hung, [{ opacity: 0 }, { opacity: 1 }], {
    duration: duration * FADE_IN,
    delay: duration * FADE_IN_DELAY,
    easing: "ease-out",
    fill: "backwards",
  });
}

/** Fade out what hangs too far away now to be on the page. */
function fadeAway(gone: Start[], layer: HTMLElement): void {
  for (const { hung, box, opacity } of gone) {
    const copy = copyAt(hung, box, layer);
    copy.style.opacity = String(opacity);
    layer.append(copy);
    fadeOut(copy);
  }
}

/**
 * Hang the wall again, and let what stays on it glide from its old place. Without a
 * motion it is there at once.
 */
export function glideToNewPlaces(
  page: HTMLElement | null,
  motion: MotionTiming | null,
  hangAgain: () => void,
): void {
  if (!page || !motion) {
    hangAgain();
    return;
  }
  // Taken from the glide when the one before is still going on.
  const before = new Map<string | HTMLElement, Start>(
    hungOn(page).map((hung) => [
      identityOf(hung),
      {
        hung,
        box: hung.getBoundingClientRect(),
        opacity: Number(getComputedStyle(hung).opacity),
        moving: motionsOf(hung).length > 0,
      },
    ]),
  );
  before.forEach(({ hung }) => endMotions(hung));
  const wall = page.querySelector<HTMLElement>(".wall-scroller");
  const layer = page.querySelector<HTMLElement>(".wall-stand-ins");
  if (wall && layer) {
    matchFrames(wall, layer);
  }
  flushSync(hangAgain);

  const after = new Map(hungOn(page).map((hung) => [identityOf(hung), hung]));
  const moves = [...after].map(([identity, hung]) => ({
    hung,
    from: before.get(identity),
    to: hung.getBoundingClientRect(),
  }));
  for (const { hung, from, to } of moves) {
    if (!isOnScreen(to) && !(from && isOnScreen(from.box))) {
      continue;
    }
    if (!from) {
      fadeIn(hung, motion);
    } else if (from.opacity < 1 || !isSameBox(from.box, to)) {
      drawAtOnce(hung);
      moveHung(
        hung,
        [
          { ...startingAt(hung, from.box, to), opacity: from.opacity },
          { ...AT_REST, opacity: 1 },
        ],
        // What moves already does not start gently again.
        from.moving ? { ...motion, easing: EASE_SETTLE } : motion,
      );
    }
  }
  if (layer) {
    const gone = [...before]
      .filter(([identity, { box }]) => !after.has(identity) && isOnScreen(box))
      .map(([, start]) => start);
    fadeAway(gone, layer);
  }
}
