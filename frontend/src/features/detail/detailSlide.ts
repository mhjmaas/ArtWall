import type { CSSProperties } from "react";
import { flushSync } from "react-dom";
import type { Artwork } from "@/lib/api";
import type { Side } from "./DetailNavigation";

interface SlideName extends CSSProperties {
  "--slide-name": string;
}

/**
 * Name the place of an artwork on the detail page after the artwork, so that a
 * step finds it again wherever it hangs next: beside, or in the middle.
 */
export function slideName({ id }: Pick<Artwork, "id">): SlideName {
  // Artwork IDs hold colons and slashes, which a name has to escape.
  return { "--slide-name": `art-${CSS.escape(id)}` };
}

// A step that starts during another one ends that one where it was going.
let sliding: ViewTransition | null = null;

/**
 * Step to the artwork at one side. The browser pictures the wall before and after
 * the step, and moves each artwork from its old place to its new one, while the
 * label fades. Only the artworks and the label take part; the rest of the page
 * changes at once and keeps working.
 */
export function slideTo(side: Side, step: () => void): void {
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (still || typeof document.startViewTransition !== "function") {
    step();
    return;
  }
  const root = document.documentElement;
  // Names the places and gives the direction, until the slide is over.
  root.dataset.slide = side;
  const transition = document.startViewTransition(() => flushSync(step));
  sliding = transition;
  transition.ready.catch(() => {
    // Rejects when there is no slide, as in a hidden tab. The step happens anyway.
  });
  const end = () => {
    if (sliding === transition) {
      sliding = null;
      delete root.dataset.slide;
    }
  };
  transition.finished.then(end, end);
}
