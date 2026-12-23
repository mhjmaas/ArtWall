/**
 * Where the wall is, as one artwork: the first in view, the last at the wall's end,
 * or the one that was asked for.
 */
export interface WallPosition {
  get: () => number;
  /** Follow the wall, unless something leads. */
  set: (position: number) => void;
  /** Lead the way on a glide that leaves out a part of the wall, until null. */
  lead: (position: number | null) => void;
  subscribe: (listener: () => void) => () => void;
}

/**
 * Keep the position outside of React's state, so that scrolling renders the wall
 * map again and not the whole wall.
 */
export function createWallPosition(): WallPosition {
  let current = 0;
  let isLed = false;
  const listeners = new Set<() => void>();
  const change = (position: number) => {
    if (position !== current) {
      current = position;
      listeners.forEach((listener) => listener());
    }
  };
  return {
    get: () => current,
    set: (position) => {
      if (!isLed) {
        change(position);
      }
    },
    lead: (position) => {
      isLed = position !== null;
      if (position !== null) {
        change(position);
      }
    },
    subscribe: (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
  };
}
