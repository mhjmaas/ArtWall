import { useEffect, useRef } from "react";
import type { Artwork } from "@/lib/api";
import { thumbnailCache } from "@/lib/thumbnailCache";

/**
 * Keep the thumbnails of artworks ready that are not on the screen yet. They load
 * along with those on the screen, or after everything on the wall.
 */
export function usePreload(
  artworks: (Artwork | undefined)[],
  afterWall = false,
): void {
  const bySha256 = new Map(
    artworks.flatMap((artwork) =>
      artwork ? [[artwork.sha256, artwork] as const] : [],
    ),
  );
  const wantedRef = useRef(bySha256);
  wantedRef.current = bySha256;
  const key = [...bySha256.keys()].join();

  useEffect(() => {
    const holds = [...wantedRef.current.values()].map((artwork) =>
      thumbnailCache.hold(artwork, document.body, afterWall),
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
