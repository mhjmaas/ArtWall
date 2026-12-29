// A drag jumps more often than this, and a pause in it lasts longer.
const REST_MS = 100;
// How often a drag may look at what it passes.
const GLANCE_MS = 80;

/** Tells one jump along the wall from a drag, which passes most of it in a glance. */
export interface JumpPace {
  /** Note a jump. The first one counts as a rest, so it can load at once. */
  jumped: () => void;
  isResting: () => boolean;
  /** Whether a drag may load something again. It counts as a look when it does. */
  mayGlance: () => boolean;
  stop: () => void;
}

/** Follow jumps, and report when the wall rests after several of them. */
export function createJumpPace(onRest: () => void): JumpPace {
  let last = -Infinity;
  let glanced = -Infinity;
  let timer: number | undefined;
  const stop = () => {
    window.clearTimeout(timer);
    timer = undefined;
  };
  return {
    jumped: () => {
      const now = performance.now();
      const dragging = now - last < REST_MS;
      last = now;
      if (dragging) {
        stop();
        timer = window.setTimeout(() => {
          timer = undefined;
          onRest();
        }, REST_MS);
      }
    },
    isResting: () => timer === undefined,
    mayGlance: () => {
      const now = performance.now();
      if (now - glanced < GLANCE_MS) {
        return false;
      }
      glanced = now;
      return true;
    },
    stop,
  };
}
