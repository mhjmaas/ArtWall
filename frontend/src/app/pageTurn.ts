/**
 * The way from one page to another, such as from the wall to Settings and back. The wall
 * and the ledge stay, and only what hangs there changes: art steps aside, or comes back
 * from the sides, and labels go and come. The browser moves pictures of what leaves,
 * because the next page is there already (turn.css).
 */

import { flushSync } from "react-dom";
import { canMove, startMove } from "@/features/detail/pageMove";
import { gliding } from "@/lib/motion";
import {
  comeIn,
  forgetNames,
  hasArrivals,
  logoPlace,
  moveAway,
  picturesInPage,
  readLeaving,
  type Pace,
} from "./pageParts";

// What a page shows may still have to load. After this long, it comes without a motion.
const ARRIVAL_WAIT_MS = 3_000;

/** After the first-time setup the art comes in for the first time, and takes its time. */
export type Occasion = "usual" | "first-art";

let stopWaiting = () => {};

function paceOf(occasion: Occasion): Pace | null {
  const isFirst = occasion === "first-art";
  const timing = gliding(isFirst ? "--duration-first-art" : "--duration-aside");
  return (
    timing && {
      ...timing,
      spread: isFirst ? 2 : 1,
      // The wall never had its pictures yet.
      patience: isFirst ? 600 : 0,
    }
  );
}

/** Do something once the page has what is to come in, right before that is drawn. */
function onceThere(act: () => void): void {
  stopWaiting();
  if (hasArrivals()) {
    act();
    return;
  }
  let frame = 0;
  const observer = new MutationObserver(() => {
    cancelAnimationFrame(frame);
    // The wall finds its place in several steps, all before the next frame.
    frame = requestAnimationFrame(() => {
      if (hasArrivals()) {
        stopWaiting();
        act();
      }
    });
  });
  observer.observe(document.body, { childList: true, subtree: true });
  const timer = window.setTimeout(() => stopWaiting(), ARRIVAL_WAIT_MS);
  stopWaiting = () => {
    observer.disconnect();
    window.clearTimeout(timer);
    cancelAnimationFrame(frame);
    stopWaiting = () => {};
  };
}

/** Change to another page while what is on this one leaves, and what is on the next one
 * comes in. */
export function turnPage(change: () => void, occasion: Occasion = "usual"): void {
  const pace = canMove() ? paceOf("usual") : null;
  const comingPace = paceOf(occasion);
  stopWaiting();
  if (!pace || !comingPace) {
    change();
    return;
  }
  const pictures = picturesInPage();
  const logo = logoPlace();
  const leaving = readLeaving(pace);
  const transition = startMove("turn", "", () => {
    flushSync(change);
    forgetNames(leaving);
  });
  let motions: Animation[] = [];
  transition.ready.then(
    () => {
      motions = moveAway(leaving);
      onceThere(() => comeIn(comingPace, pictures, logo));
    },
    () => {
      // Rejects when nothing moves, as in a hidden tab. The page changes anyway.
    },
  );
  // Kept on the page, they would hold the pictures of the next motion.
  const end = () => motions.forEach((motion) => motion.cancel());
  transition.finished.then(end, end);
}
