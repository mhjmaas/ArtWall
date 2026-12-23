import { useEffect, useRef } from "react";
import type { Artwork } from "@/lib/api";
import { thumbnailCache, type Hold } from "@/lib/thumbnailCache";

export interface OpeningAhead {
  /** The artwork is pointed at, or has the focus, and may be opened next. */
  prepare: (place: HTMLElement) => void;
  forget: () => void;
}

/**
 * Load the large thumbnail of an artwork before its page opens with it, where the wall
 * shows the small one. It never waits in the way of what is on the wall.
 */
export function useOpeningAhead(artwork: Artwork | undefined): OpeningAhead {
  const holdRef = useRef<Hold | null>(null);
  const forget = () => {
    holdRef.current?.release();
    holdRef.current = null;
  };
  useEffect(() => forget, [artwork?.sha256]);
  return {
    prepare: (place) => {
      if (artwork && !holdRef.current) {
        const hold = thumbnailCache.hold(artwork, "large", place, true);
        // The page of the artwork tells about a failure.
        hold.entry.catch(() => undefined);
        holdRef.current = hold;
      }
    },
    forget,
  };
}
