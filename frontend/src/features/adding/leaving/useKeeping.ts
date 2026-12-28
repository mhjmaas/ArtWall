import { useEffect } from "react";
import type { PictureToAdd } from "@/features/adding/pictureToAdd";
import { keep, type KeptPicture } from "./keptPicture";

/** Moving a crop changes it with every frame. */
const SOON_MS = 200;

/**
 * Keep what the user did with a picture in this browser, shortly after each change. Not
 * before all of it arrived, because without the picture there is nothing to go on with.
 */
export function useKeeping(
  { id, chosenAt, language }: PictureToAdd,
  values: Omit<KeptPicture, "id" | "chosenAt" | "language">,
  options: {
    /** The user has not said yet whether to go on with what is kept. */
    asks: boolean;
    saving: boolean;
  },
): void {
  const { asks, saving } = options;
  const written =
    id === null || asks
      ? null
      : JSON.stringify({ id, chosenAt, language, ...values });
  useEffect(() => {
    if (written === null) {
      return;
    }
    const write = () => keep(written);
    if (saving) {
      // At once, so that nothing is kept again after it was saved.
      write();
      return;
    }
    const timer = window.setTimeout(write, SOON_MS);
    window.addEventListener("pagehide", write);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("pagehide", write);
    };
  }, [written, saving]);
}
