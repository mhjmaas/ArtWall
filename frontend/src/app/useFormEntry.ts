import { useRef } from "react";
import {
  formBehindSources,
  historyIndex,
  pushEntry,
  replaceEntry,
} from "@/lib/navigation/historyEntry";
import { sourcesPath } from "@/lib/navigation/routing";
import type { FilterState } from "@/lib/wallState";

/**
 * Follow the form with an artwork's details through the browser's history. The
 * metadata sources that it opens are one entry after it, and the form waits behind
 * them with everything that was typed.
 */
export function useFormEntry(filters: FilterState) {
  const indexRef = useRef<number | null>(null);
  return {
    /** The form is open at the current entry. */
    start: () => {
      indexRef.current = historyIndex();
    },
    openSources: (artworkId: string) =>
      pushEntry({ openedFromForm: artworkId }, sourcesPath(filters)),
    /** The artwork of the form has another Artwork ID, while the sources are open. */
    follow: (artworkId: string) =>
      replaceEntry({ openedFromForm: artworkId }, sourcesPath(filters)),
    /** Which of both belongs to the current entry, or null for neither. */
    shown: (): "form" | "sources" | null => {
      const { current: index } = indexRef;
      if (index === null) {
        return null;
      }
      if (historyIndex() === index) {
        return "form";
      }
      const after = historyIndex() === index + 1;
      return after && formBehindSources() !== null ? "sources" : null;
    },
  };
}
