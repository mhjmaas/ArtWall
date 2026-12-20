import type { MouseEvent } from "react";
import { flushSync } from "react-dom";

/**
 * Do what a button is for when that takes the button itself away, and move the focus
 * to what takes its place. The second click of a double click would press that.
 */
export function pressAway(
  event: MouseEvent<HTMLButtonElement>,
  action: () => void,
  next: () => HTMLElement | null | undefined,
): void {
  const { currentTarget: button, detail: clicks } = event;
  if (clicks > 1 || button.getAttribute("aria-disabled") === "true") {
    return;
  }
  flushSync(action);
  next()?.focus({ preventScroll: true });
}
