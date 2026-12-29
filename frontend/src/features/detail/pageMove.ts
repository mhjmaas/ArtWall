/** What moves, as the root element's data attribute names it: things on the detail page,
 * or all of a page as it makes room for another one. */
type Move = "slide" | "edit" | "turn";

const underWay: Partial<Record<Move, ViewTransition>> = {};

/** The browser can move things between two pictures of the page, and may. */
export function canMove(): boolean {
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  return !still && typeof document.startViewTransition === "function";
}

/**
 * Change the page while the browser moves what is on it from its old place to its
 * new one. The data attribute names what moves and tells the direction for as long
 * as that takes. A move that starts during another one ends that one where it was
 * going.
 */
export function startMove(
  move: Move,
  direction: string,
  /** Has changed the page when it is done, so it renders at once. */
  change: () => void | Promise<void>,
  /** The move is over, and no other of its kind has taken its place. */
  onEnd?: () => void,
): ViewTransition {
  const root = document.documentElement;
  root.dataset[move] = direction;
  const transition = document.startViewTransition(change);
  underWay[move] = transition;
  transition.ready.catch(() => {
    // Rejects when nothing moves, as in a hidden tab. The page changes anyway.
  });
  const end = () => {
    if (underWay[move] === transition) {
      delete underWay[move];
      delete root.dataset[move];
      onEnd?.();
    }
  };
  transition.finished.then(end, end);
  return transition;
}
