import { useEffect, useRef, useState, type RefObject } from "react";
import type { Artwork } from "@/lib/api";
import type { PictureState } from "@/components/FramedPicture";
import { thumbnailCache } from "@/lib/thumbnailCache";

interface Thumbnail {
  placeRef: RefObject<HTMLDivElement | null>;
  state: PictureState;
  image: { src: string | undefined };
}

// How far from the screen a thumbnail loads, further along the wall's direction.
const NEAR_SCREEN = "200px 600px";

/** Show a thumbnail from the shared cache, held while its place is near the screen. */
export function useThumbnail(
  { sha256, thumbnail_url }: Pick<Artwork, "sha256" | "thumbnail_url">,
  /** Its place is about to come near. */
  soon = false,
): Thumbnail {
  const placeRef = useRef<HTMLDivElement>(null);
  const [nearNow, setNear] = useState(false);
  const near = nearNow || soon;
  const [entry, setEntry] = useState(() => thumbnailCache.peek(sha256));
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const place = placeRef.current;
    if (!place) {
      return;
    }
    const observer = new IntersectionObserver(
      (changes) => setNear(changes.at(-1)?.isIntersecting ?? false),
      // The margin reaches into a scrolling element only when that is the root.
      { root: place.closest(".wall-scroller"), rootMargin: NEAR_SCREEN },
    );
    observer.observe(place);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const place = placeRef.current;
    if (!near || !place) {
      return;
    }
    let active = true;
    const hold = thumbnailCache.hold({ sha256, thumbnail_url }, place);
    hold.entry.then(
      (loaded) => {
        if (active) {
          setEntry(loaded);
          setFailed(false);
        }
      },
      () => {
        if (active) {
          setFailed(true);
        }
      },
    );
    return () => {
      active = false;
      hold.release();
    };
  }, [near, sha256, thumbnail_url]);

  // Away from the screen an entry may be evicted, which ends its URL. Coming near
  // renders this again, and the place then waits for the new entry.
  const src =
    entry && thumbnailCache.peek(sha256) === entry ? entry.url : undefined;
  return {
    placeRef,
    state: src ? "loaded" : failed ? "unavailable" : "loading",
    image: { src },
  };
}
