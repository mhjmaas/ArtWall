/**
 * Where the wall is, as one artwork: the first in view, the last at the wall's end,
 * or the one that was asked for.
 */
export interface WallPosition {
  get: () => number;
  set: (position: number) => void;
  subscribe: (listener: () => void) => () => void;
}

/**
 * Keep the position outside of React's state, so that scrolling renders the wall
 * map again and not the whole wall.
 */
export function createWallPosition(): WallPosition {
  let current = 0;
  const listeners = new Set<() => void>();
  return {
    get: () => current,
    set: (position) => {
      if (position !== current) {
        current = position;
        listeners.forEach((listener) => listener());
      }
    },
    subscribe: (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
  };
}
