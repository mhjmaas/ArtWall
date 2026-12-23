/** How the wall glides along to an artwork, and what it leaves out of a long way. */

import type { Hang } from "./hang";

/**
 * A long way without its middle. Until the glide ends, everything that hangs from the
 * join on is hung directly after what the glide leaves, so that one unbroken wall goes
 * by.
 */
export interface Detour {
  /** 1 to the right along the wall, and -1 to the left. */
  ahead: 1 | -1;
  /** Where the part that the glide leaves is cut off. */
  leave: number;
  /** Where the part that it arrives in is cut off, which hangs there instead. */
  join: number;
}

// The way of a detour, in screens, give or take a group of artworks.
const DETOUR_SCREENS = 3;
const SHORTEST_MS = 700;
const MS_PER_SCREEN = 290;
const LONGEST_MS = 1650;

/** The share of the way that is done at a share of the time. It starts and ends slowly,
 * and is fastest halfway. */
export function easeGlide(time: number): number {
  return time ** 3 * (time * (6 * time - 15) + 10);
}

// Between two of these the wall moves evenly, which is too short to see.
const GLIDE_STEPS = 100;

/**
 * How the wall moves on a glide, for the browser to play by itself. It is written out in
 * steps, because Safari plays an easing with `linear()` in the page, along with
 * everything else that the page does.
 */
export function glideKeyframes(distance: number): Keyframe[] {
  return Array.from({ length: GLIDE_STEPS + 1 }, (_, step) => ({
    transform: `translateX(${-distance * easeGlide(step / GLIDE_STEPS)}px)`,
  }));
}

export function glideDuration(distance: number, screen: number): number {
  const screens = Math.abs(distance) / screen;
  return Math.min(LONGEST_MS, SHORTEST_MS + MS_PER_SCREEN * screens);
}

/** Leave out the middle of a long way, or return null for one that is short enough. */
export function planDetour(
  hang: Hang,
  from: number,
  to: number,
  screen: number,
): Detour | null {
  if (Math.abs(to - from) <= (DETOUR_SCREENS + 1) * screen) {
    return null;
  }
  const ahead = to > from ? 1 : -1;
  // The join is in the middle of the screen halfway, when the wall goes fastest. It is
  // never on the screen at the start or the end, however wide a group is.
  const half = (DETOUR_SCREENS * screen) / 2;
  const [before, after] = ahead > 0 ? [to, from] : [from, to];
  const cutBefore = startOfHanging(
    hang,
    hang.groupAtX(before + screen / 2 - half),
  );
  const cutAfter = startOfHanging(
    hang,
    hang.groupAtX(after + screen / 2 + half) + 1,
  );
  const [leave, join] =
    ahead > 0 ? [cutAfter, cutBefore] : [cutBefore, cutAfter];
  // Wide groups can leave nothing between the two parts.
  return ahead * (join - leave) > 0 ? { ahead, leave, join } : null;
}

/** How far the part that the glide arrives in is moved to hang after the other. */
export function detourShift({ leave, join }: Detour): number {
  return leave - join;
}

/** Where something that hangs at x is on a detour, or null when that leaves it out. */
export function onDetour(detour: Detour, x: number): number | null {
  const { ahead, leave, join } = detour;
  const isAfter = (cut: number) => x > cut - 0.5;
  if (ahead > 0 ? !isAfter(leave) : isAfter(leave)) {
    return x;
  }
  return (ahead > 0 ? isAfter(join) : !isAfter(join))
    ? x + detourShift(detour)
    : null;
}

/**
 * The start of a group of artworks, with its section's heading when it is the first.
 * What hangs before it is all to its left, so the wall can be cut there.
 */
function startOfHanging(hang: Hang, group: number): number {
  const position = hang.firstPosition(group);
  const section = hang.sectionOf(position);
  const heading =
    hang.sectionStart(section) === position ? hang.headingOf(section) : null;
  return heading?.x ?? Math.min(...hang.places(group).map((place) => place.x));
}
