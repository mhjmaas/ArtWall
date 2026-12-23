import { useRef } from "react";
import {
  artworkBehindSetup,
  historyIndex,
  pushEntry,
} from "@/lib/navigation/historyEntry";

/**
 * Follow the entry of an artwork that Settings was opened over. The artwork waits
 * behind it as it is, with the mat that was chosen or the form with all that was
 * typed, for as long as the user moves through Settings.
 */
export function useArtworkEntry() {
  const indexRef = useRef<number | null>(null);
  return {
    /** The form of the artwork opened, which Settings must not take away either. */
    formOpened: () => {
      if (artworkBehindSetup() === null) {
        indexRef.current = historyIndex();
      }
    },
    openSetup: (artworkId: string, path: string) => {
      indexRef.current = historyIndex();
      pushEntry({ openedFromArtwork: artworkId }, path);
    },
    /** Which of both belongs to the current entry, or null for neither. */
    shown: (): "artwork" | "setup" | null => {
      const { current: index } = indexRef;
      if (index === null || historyIndex() < index) {
        return null;
      }
      if (historyIndex() === index) {
        return "artwork";
      }
      return artworkBehindSetup() === null ? null : "setup";
    },
  };
}
