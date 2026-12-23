import { useEffect, useRef } from "react";
import type { Artwork } from "@/lib/api";
import { thumbnailCache } from "@/lib/thumbnailCache";
import type { ThumbnailSize } from "@/lib/thumbnailSize";

/** An artwork, and the size that it will be shown with. */
export interface Preload {
  artwork: Artwork;
  size: ThumbnailSize;
}

/** For artworks that come onto the detail page. */
export function forDetail(...artworks: (Artwork | undefined)[]): Preload[] {
  return artworks.flatMap((artwork) =>
    artwork ? [{ artwork, size: "large" }] : [],
  );
}

/**
 * Keep the thumbnails of artworks ready that are not on the screen yet. They load
 * along with those on the screen, or after everything on the wall.
 */
export function usePreload(preloads: Preload[], afterWall = false): void {
  const wanted = new Map(
    preloads.map((preload) => [
      `${preload.size} ${preload.artwork.sha256}`,
      preload,
    ]),
  );
  const wantedRef = useRef(wanted);
  wantedRef.current = wanted;
  const key = [...wanted.keys()].join();

  useEffect(() => {
    const holds = [...wantedRef.current.values()].map(({ artwork, size }) =>
      thumbnailCache.hold(artwork, size, document.body, afterWall),
    );
    for (const hold of holds) {
      // The place that shows the thumbnail reports a failure.
      hold.entry.catch(() => undefined);
    }
    return () => {
      for (const hold of holds) {
        hold.release();
      }
    };
  }, [key, afterWall]);
}
