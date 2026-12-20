// A drag jumps more often than this, and a pause in it lasts longer.
const REST_MS = 100;

/** Tells one jump along the wall from a drag, which passes most of it unseen. */
export interface JumpPace {
  /** Note a jump. The first one counts as a rest, so it can load at once. */
  jumped: () => void;
  isResting: () => boolean;
  stop: () => void;
}

/** Follow jumps, and report when the wall rests after several of them. */
export function createJumpPace(onRest: () => void): JumpPace {
  let last = -Infinity;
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
    stop,
  };
}
