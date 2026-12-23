import type { CSSProperties } from "react";
import { flushSync } from "react-dom";
import type { Artwork } from "@/lib/api";
import type { Side } from "./DetailNavigation";
import { canMove, startMove } from "./pageMove";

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

/**
 * Step to the artwork at one side. The browser pictures the wall before and after
 * the step, and moves each artwork from its old place to its new one, while the
 * label fades. Only the artworks and the label take part; the rest of the page
 * changes at once and keeps working.
 */
export function slideTo(side: Side, step: () => void): void {
  if (canMove()) {
    startMove("slide", side, () => flushSync(step));
  } else {
    step();
  }
}
