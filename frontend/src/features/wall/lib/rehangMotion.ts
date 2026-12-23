/**
 * Another choice or order of art rearranges the wall: what stays glides to its new
 * place, and the rest leaves and arrives past the nearest side of the screen.
 */

import {
  AT_REST,
  EASE_SETTLE,
  endMotions,
  frameOf,
  isOnScreen,
  keepsStill,
  motionsOf,
  moveHung,
  shownAt,
  type Box,
} from "./hangMotion";
import {
  drawAtOnce,
  HEADING,
  isLeaving,
  readStandIns,
  removeAfter,
} from "./standIns";

// Its easing is --ease-glide.
const GLIDE = { duration: 600, easing: "cubic-bezier(0.5, 0, 0.2, 1)" };
// What moves already does not start gently again.
const GO_ON = { duration: 600, easing: EASE_SETTLE };
// As --duration-quick and --duration-lift.
const FADE_OUT = { duration: 150, easing: "ease-out" };
const FADE_IN = { duration: 350, easing: "ease-out", delay: 250 };
// Neighbors start a little after each other, as if by hand.
const STAGGER_MS = 35;
const STAGGERED = 4;
// What hangs just off the screen still throws its shadow on it.
const SHADOW = 60;

interface MovingCopy {
  copy: HTMLElement;
  /** Where its frame is now. */
  from: DOMRect;
  moving: boolean;
}

/** Where a frame is just past the side of the screen that is nearest to it. */
function besideScreen({ left, top, width }: Box): Box {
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

function distance(one: Box, other: Box): number {
  return Math.hypot(one.left - other.left, one.top - other.top);
}

/** Find the nearest copy of an artwork, which can hang in several places. */
function nearestCopy(
  copies: Iterable<MovingCopy>,
  artworkId: string | undefined,
  to: DOMRect,
): MovingCopy | undefined {
  return [...copies]
    .filter(({ copy }) => artworkId && copy.dataset.standsFor === artworkId)
    .sort((one, other) => distance(one.from, to) - distance(other.from, to))
    .at(0);
}

function delayAt(index: number): number {
  return (index % STAGGERED) * STAGGER_MS;
}

/** Fade the headings over, except those that say the same in the same place. */
function changeHeadings(wall: HTMLElement | null, before: HTMLElement[]): void {
  const after = [
    ...(wall?.querySelectorAll<HTMLElement>(`.${HEADING}`) ?? []),
  ].filter((heading) => isOnScreen(heading.getBoundingClientRect()));
  const isSame = (one: HTMLElement, other: HTMLElement) =>
    one.textContent === other.textContent &&
    distance(one.getBoundingClientRect(), other.getBoundingClientRect()) < 1;
  const staying = before.filter((copy) =>
    after.some((heading) => isSame(copy, heading)),
  );
  const arriving = after.filter(
    (heading) => !staying.some((copy) => isSame(copy, heading)),
  );
  for (const copy of before) {
    if (staying.includes(copy)) {
      copy.remove();
    } else {
      fadeOut(copy);
    }
  }
  for (const heading of arriving) {
    moveHung(heading, [{ opacity: 0 }, { opacity: 1 }], {
      ...FADE_IN,
      fill: "backwards",
    });
  }
}

/** Fade a copy, which goes on with the motion that it was in. */
function fadeOut(copy: HTMLElement): void {
  const { opacity } = getComputedStyle(copy);
  removeAfter(
    copy,
    moveHung(copy, [{ opacity }, { opacity: 0 }], {
      ...FADE_OUT,
      fill: "forwards",
    }),
  );
}

/** Put the new wall in the place of the copies, from where each of them is now. */
export function rehang(wall: HTMLElement | null, layer: HTMLElement): void {
  if (keepsStill()) {
    layer.replaceChildren();
    return;
  }
  const { artworks, headings } = readStandIns(layer);
  const waiting = new Set<MovingCopy>(
    artworks.map((copy) => ({
      copy,
      from: frameOf(copy),
      moving: motionsOf(copy).length > 0,
    })),
  );
  const hung = [...(wall?.querySelectorAll<HTMLElement>("a") ?? [])].map(
    (link) => ({
      link,
      rest: { place: link.getBoundingClientRect(), frame: frameOf(link) },
    }),
  );
  changeHeadings(wall, headings);

  hung.forEach(({ link, rest }, index) => {
    const taken = nearestCopy(waiting, link.dataset.artworkId, rest.frame);
    if (!taken && !isOnScreen(rest.frame)) {
      return;
    }
    const from = taken ? taken.from : besideScreen(rest.frame);
    if (taken) {
      waiting.delete(taken);
      taken.copy.remove();
    }
    drawAtOnce(link);
    moveHung(
      link,
      [shownAt(rest, from), AT_REST],
      taken?.moving
        ? GO_ON
        : { ...GLIDE, delay: delayAt(index), fill: "backwards" },
    );
  });

  const leaving = [...waiting].filter(({ copy }) => !isLeaving(copy));
  leaving.forEach(({ copy }) => endMotions(copy));
  const rests = leaving.map(({ copy }) => ({
    place: copy.getBoundingClientRect(),
    frame: frameOf(copy),
  }));
  leaving.forEach(({ copy, from, moving }, index) => {
    const motion = moveHung(
      copy,
      [
        shownAt(rests[index], from),
        shownAt(rests[index], besideScreen(from)),
      ],
      {
        ...(moving ? GO_ON : { ...GLIDE, delay: delayAt(index) }),
        fill: "both",
      },
    );
    removeAfter(copy, motion);
  });
}

/** Take the copies away while the new wall is still to come. */
export function fadeStandIns(layer: HTMLElement): void {
  if (keepsStill()) {
    layer.replaceChildren();
    return;
  }
  const { artworks, headings } = readStandIns(layer);
  [...artworks.filter((copy) => !isLeaving(copy)), ...headings].forEach(fadeOut);
}
