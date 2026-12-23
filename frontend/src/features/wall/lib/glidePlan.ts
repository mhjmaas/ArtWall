/** How the wall glides along to an artwork, as one or two stretches of it. */

export interface GlideLeg {
  from: number;
  to: number;
  /** In milliseconds. */
  duration: number;
  /** The share of the way that is done at a share of the time. */
  ease: (time: number) => number;
}

// In screens. Any faster than this, the artworks on the way would only flicker.
const FURTHEST_SEEN = 3;
const SHORTEST_MS = 350;
const MS_PER_SCREEN = 120;

// A longer way leaves out the middle, where the wall goes fastest. Both stretches
// have about the same speed there, so that the cut between them does not show.
const AWAY = { screens: 1.25, duration: 280 };
const ARRIVING = { screens: 1.4, duration: 420 };

const speedUp = (time: number) => time ** 3;
const slowDown = (time: number) => 1 - (1 - time) ** 4;
const speedUpAndSlowDown = (time: number) =>
  time < 0.5 ? 4 * time ** 3 : 1 - (2 - 2 * time) ** 3 / 2;

/** Plan the way between two places on the wall, for a screen of this width. */
export function planGlide(
  from: number,
  to: number,
  screen: number,
): GlideLeg[] {
  const screens = Math.abs(to - from) / screen;
  if (screens <= FURTHEST_SEEN) {
    const duration = SHORTEST_MS + MS_PER_SCREEN * screens;
    return [{ from, to, duration, ease: speedUpAndSlowDown }];
  }
  const ahead = Math.sign(to - from) * screen;
  return [
    {
      from,
      to: from + ahead * AWAY.screens,
      duration: AWAY.duration,
      ease: speedUp,
    },
    {
      from: to - ahead * ARRIVING.screens,
      to,
      duration: ARRIVING.duration,
      ease: slowDown,
    },
  ];
}
