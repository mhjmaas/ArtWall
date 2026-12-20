import { flushSync } from "react-dom";

// As --duration-lift and --ease-settle.
const TIMING = { duration: 350, easing: "cubic-bezier(0.16, 1, 0.3, 1)" };
const MOTION_ID = "step";

function onScreen({ left, right }: DOMRect): boolean {
  return right > 0 && left < window.innerWidth;
}

/**
 * Hang the wall again, and let the artworks that stay glide from their old places.
 * Only transforms and opacity move, so nothing is laid out again on the way.
 */
export function animateStep(wall: HTMLElement, hangAgain: () => void): void {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    hangAgain();
    return;
  }
  const places = () => [...wall.querySelectorAll<HTMLElement>("a")];
  // Taken from the glide when the step before is still going on.
  const before = new Map(
    places().map((place) => [place, place.getBoundingClientRect()]),
  );
  for (const place of before.keys()) {
    for (const motion of place.getAnimations()) {
      if (motion.id === MOTION_ID) {
        motion.cancel();
      }
    }
  }
  flushSync(hangAgain);

  const moves = places().map((place) => ({
    place,
    from: before.get(place),
    to: place.getBoundingClientRect(),
  }));
  for (const { place, from, to } of moves) {
    if (!onScreen(to) && !(from && onScreen(from))) {
      continue;
    }
    const start: Keyframe = from
      ? {
          transformOrigin: "0 0",
          transform:
            `translate(${from.left - to.left}px, ${from.top - to.top}px) ` +
            `scale(${from.width / to.width})`,
        }
      : { opacity: 0 };
    const end: Keyframe = from
      ? { transformOrigin: "0 0", transform: "none" }
      : { opacity: 1 };
    place.animate([start, end], { ...TIMING, id: MOTION_ID });
  }
}
