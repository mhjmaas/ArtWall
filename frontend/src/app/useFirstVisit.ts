import { useEffect } from "react";
import type { FirstSetup } from "@/features/first-setup/useFirstSetup";

/** Have the first-time setup open by itself once, on the first visit to the wall, and
 * keep its first step there and at its own address. */
export function useFirstVisit(
  { progress, goTo }: FirstSetup,
  atWall: boolean,
  inFirstSetup: boolean,
  open: () => void,
): void {
  const neverOpened =
    progress !== null && !progress.finished && !progress.step;
  useEffect(() => {
    if (!neverOpened || !(atWall || inFirstSetup)) {
      return;
    }
    if (atWall) {
      open();
    }
    goTo(progress.asks_language ? "language" : "folders");
  }, [neverOpened, atWall, inFirstSetup]);
}
