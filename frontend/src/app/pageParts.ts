/** What hangs on a page, for the motion to another one (pageTurn.ts). */

import {
  besideScreen,
  delayAt,
  frameOf,
  isOnScreen,
  moveHung,
} from "@/features/wall/lib/hangMotion";
import { drawAtOnce, WORDS } from "@/features/wall/lib/standIns";
import type { MotionTiming } from "@/lib/motion";

const WALL_ART = "#wall .wall-scroller a";
// The artworks before and after the one that is open.
const NEIGHBORS = ".detail-neighbor";
// The one artwork or picture that a page is about.
const PICTURES = ".detail-picture, .adding-picture";
// What stands behind it, with the evening light.
const BEHIND = ".detail-hanging, .adding-frame, .adding-hung";
// Labels, and words in the place of an artwork. Not those about loading, which may not
// have come up yet.
const LABELS = [
  ".setup-main",
  ".curator-main",
  ".first-setup-main",
  ".detail-side",
  ".detail-main > .wall-message:not(.appears-delayed)",
  ".adding-label",
  ".adding-work > :not(.adding-hung)",
].join(", ");
const PAINTED = `#wall .${WORDS}`;
// What only fades: words on the wall, and what was open over it.
const FADING = [
  PAINTED,
  "#wall .wall-message",
  ".wall-notice",
  ".detail-notice",
  ".passing-frames",
  ".menu-panel",
  ".curate-again",
  ".question-dialog",
  ".logo-corner",
].join(", ");

// As --duration-quick.
const QUICK = 150;
// As --duration-lift.
const FADE_IN = { duration: 350, easing: "ease-out", delay: 250 };
// The art comes back once the labels are mostly gone.
const LABELS_GO_MS = 100;

/** How the art goes and comes. */
export interface Pace extends MotionTiming {
  /** How much longer than usual neighbors wait for each other. */
  spread: number;
  /** Art that comes waits this long for its pictures at most, in milliseconds. */
  patience: number;
}

/** A part of the page that is left. */
interface Leaving {
  element: HTMLElement;
  /** What the browser's picture of it is called. */
  name: string;
  /** How it goes when it waits behind the next page, and when it is closed. */
  aside: Keyframe[];
  closing: Keyframe[];
  timing: KeyframeAnimationOptions;
}

function shown(selector: string): HTMLElement[] {
  return [...document.querySelectorAll<HTMLElement>(selector)].filter((one) => {
    const box = one.getBoundingClientRect();
    return box.width > 0 && isOnScreen(box);
  });
}

/** How far a frame is from its place past the nearest side of the screen. */
function wayAside(hung: HTMLElement): number {
  const frame = frameOf(hung);
  return besideScreen(frame).left - frame.left;
}

/** Name what is on the page, and tell how each part leaves it. The names have to go
 * again once the browser has its pictures. */
export function readLeaving(pace: Pace): Leaving[] {
  const { duration, easing, spread } = pace;
  // Whatever moves stays as clear as it is.
  const still = { opacity: 1, transform: "none" };
  const art = shown(`${WALL_ART}, ${NEIGHBORS}`).map((element, index) => {
    const aside = [
      still,
      { opacity: 1, transform: `translateX(${wayAside(element)}px)` },
    ];
    const delay = delayAt(index) * spread;
    return { element, aside, closing: aside, timing: { duration, easing, delay } };
  });
  const pictures = shown(PICTURES).map((element) => ({
    element,
    aside: [
      still,
      { opacity: 1, transform: `translateX(${wayAside(element)}px)` },
    ],
    closing: [still, { opacity: 0, transform: "scale(0.6)" }],
    timing: { duration, easing },
  }));
  const labels = shown(LABELS).map((element) => {
    const sinks = [still, { opacity: 0, transform: "translateY(8px)" }];
    const timing = { duration: QUICK, easing: "ease-in" };
    return { element, aside: sinks, closing: sinks, timing };
  });
  const fading = shown(FADING).map((element) => {
    const fades = [{ opacity: 1 }, { opacity: 0 }];
    const timing = { duration: QUICK, easing: "ease-out" };
    return { element, aside: fades, closing: fades, timing };
  });
  shown(BEHIND).forEach((element) => {
    element.dataset.leaves = "";
  });
  return [...art, ...pictures, ...labels, ...fading].map((part, index) => {
    const name = `turn-${index}`;
    part.element.style.viewTransitionName = name;
    return { ...part, name };
  });
}

/** Take the names away, or what stays in the page would be pictured again. */
export function forgetNames(leaving: Leaving[]): void {
  for (const { element } of leaving) {
    element.style.viewTransitionName = "";
  }
  for (const behind of document.querySelectorAll<HTMLElement>("[data-leaves]")) {
    delete behind.dataset.leaves;
  }
}

/** Move the browser's pictures of what left. A part that shows still did not leave, so its
 * picture is not to cover it. */
export function moveAway(leaving: Leaving[]): Animation[] {
  return leaving.map(({ element, name, aside, closing, timing }) => {
    const isThere = element.getClientRects().length > 0;
    return document.documentElement.animate(
      isThere ? { opacity: [0, 0] } : element.isConnected ? aside : closing,
      {
        ...(isThere ? {} : timing),
        fill: "both",
        pseudoElement: `::view-transition-old(${name})`,
      },
    );
  });
}

/** Where the logo is painted, in the corner of the page or on the wall. */
export function logoPlace(): DOMRect | null {
  const [logo] = shown(`.logo-corner, ${PAINTED} .logo`);
  return logo?.getBoundingClientRect() ?? null;
}

function isSamePlace(logo: HTMLElement, before: DOMRect | null): boolean {
  const { left, top } = logo.getBoundingClientRect();
  return (
    before !== null &&
    Math.abs(left - before.left) < 1 &&
    Math.abs(top - before.top) < 1
  );
}

/** The pictures on the page, also those that wait behind another one. */
export function picturesInPage(): Set<Element> {
  return new Set(document.querySelectorAll(PICTURES));
}

/** Start the motion of a part in turn.css, also when it had that before. */
function arrive(element: HTMLElement): void {
  element.dataset.arrives = "";
}

/** Whether the page has something to come in yet. */
export function hasArrivals(): boolean {
  return shown(`${WALL_ART}, ${PICTURES}, ${LABELS}`).length > 0;
}

/** Hold the art beside the screen until its pictures are there, which load already. */
function playOncePictured(
  motions: Animation[],
  art: HTMLElement[],
  patience: number,
): void {
  const until = performance.now() + patience;
  const look = () => {
    const isLoading = art.some((hung) =>
      hung.querySelector('[data-picture="loading"]'),
    );
    if (isLoading && performance.now() < until) {
      requestAnimationFrame(look);
    } else {
      motions.forEach((motion) => motion.play());
    }
  };
  motions.forEach((motion) => motion.pause());
  look();
}

/**
 * Have what is on the page come in: art from the sides, a picture closer unless it only
 * waited behind the page before, and labels from below. All of it can be used on its way.
 */
export function comeIn(
  pace: Pace,
  picturesBefore: Set<Element>,
  logoBefore: DOMRect | null,
): void {
  const { duration, easing, spread, patience } = pace;
  const fromSide = (hung: HTMLElement, index: number) => {
    const from = `translateX(${wayAside(hung)}px)`;
    drawAtOnce(hung);
    return moveHung(hung, [{ transform: from }, { transform: "none" }], {
      duration,
      easing,
      delay: LABELS_GO_MS + delayAt(index) * spread,
      fill: "backwards",
    });
  };
  const art = shown(`${WALL_ART}, ${NEIGHBORS}`);
  const motions = art.map(fromSide);
  for (const picture of shown(PICTURES)) {
    if (picturesBefore.has(picture)) {
      delete picture.dataset.arrives;
      fromSide(picture, 0);
    } else {
      arrive(picture);
    }
  }
  shown(`${LABELS}, ${BEHIND}`).forEach(arrive);
  for (const logo of shown(".logo-corner")) {
    if (!isSamePlace(logo, logoBefore)) {
      arrive(logo);
    }
  }
  for (const painted of shown(PAINTED)) {
    const logo = painted.querySelector<HTMLElement>(".logo");
    if (!logo || !isSamePlace(logo, logoBefore)) {
      const fades = moveHung(painted, [{ opacity: 0 }, { opacity: 1 }], {
        ...FADE_IN,
        fill: "backwards",
      });
      motions.push(fades);
    }
  }
  if (patience > 0) {
    playOncePictured(motions, art, patience);
  }
}
