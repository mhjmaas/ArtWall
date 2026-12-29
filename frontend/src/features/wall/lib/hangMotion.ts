/** What the motions of hung artwork have in common. */

/** As --ease-settle. */
export const EASE_SETTLE = "cubic-bezier(0.16, 1, 0.3, 1)";
export const AT_REST: Keyframe = { transformOrigin: "0 0", transform: "none" };

// Neighbors start a little after each other, as if by hand.
const STAGGER_MS = 35;
const STAGGERED = 4;
// What hangs just off the screen still throws its shadow on it.
const SHADOW = 60;

// Names them among an element's animations, so that one can take over from another.
const MOTION_ID = "hang";

/** Whether motion is unwanted, which leaves only the change itself. */
export function keepsStill(): boolean {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

export function isOnScreen({ left, right }: DOMRect): boolean {
  return right > 0 && left < window.innerWidth;
}

export interface Box {
  left: number;
  top: number;
  width: number;
}

/** Where a frame is just past the side of the screen that is nearest to it. */
export function besideScreen({ left, top, width }: Box): Box {
  const middle = left + width / 2;
  return {
    left:
      middle < window.innerWidth / 2
        ? -width - SHADOW
        : window.innerWidth + SHADOW,
    top,
    width,
  };
}

/** How long an artwork waits for the neighbors that start before it. */
export function delayAt(index: number): number {
  return (index % STAGGERED) * STAGGER_MS;
}

/** An artwork at rest: its place, and the frame that hangs in the middle of it. */
export interface Rest {
  place: Box;
  frame: Box;
}

/** The frame of a hung artwork, which is narrower or lower than its place. */
export function frameOf(hung: HTMLElement): DOMRect {
  return (
    hung.querySelector(".framed-picture") ?? hung
  ).getBoundingClientRect();
}

/** Show an artwork as if its frame were somewhere else. */
export function shownAt({ place, frame }: Rest, box: Box): Keyframe {
  const scale = box.width / frame.width;
  const x = box.left - place.left - scale * (frame.left - place.left);
  const y = box.top - place.top - scale * (frame.top - place.top);
  return {
    transformOrigin: "0 0",
    transform: `translate(${x}px, ${y}px) scale(${scale})`,
  };
}

/** The motions of a hung element that are under way. */
export function motionsOf(element: HTMLElement): Animation[] {
  return element.getAnimations().filter(({ id }) => id === MOTION_ID);
}

/** Put a hung element where it belongs, before it is measured or moves again. */
export function endMotions(element: HTMLElement): void {
  for (const motion of motionsOf(element)) {
    motion.cancel();
  }
}

/** Move a hung element. Only transforms and opacity may change, so that nothing is
 * laid out again on the way. */
export function moveHung(
  element: HTMLElement,
  keyframes: Keyframe[],
  timing: KeyframeAnimationOptions,
): Animation {
  return element.animate(keyframes, { ...timing, id: MOTION_ID });
}
