import {
  useEffect,
  useRef,
  useState,
  type ComponentProps,
  type RefObject,
} from "react";
import type { Artwork } from "@/lib/api";
import type { PictureState } from "@/components/FramedPicture";
import { thumbnailCache, type ThumbnailEntry } from "@/lib/thumbnailCache";
import type { ThumbnailSize } from "@/lib/thumbnailSize";

interface Thumbnail {
  placeRef: RefObject<HTMLDivElement | null>;
  state: PictureState;
  image: Pick<ComponentProps<"img">, "src" | "decoding">;
}

interface Shown {
  entry: ThumbnailEntry | undefined;
  /** It took the place of another size of the same picture. */
  swapped: boolean;
}

// How far from the screen a thumbnail loads, further along the wall's direction.
const NEAR_SCREEN = "200px 600px";

/**
 * Show a thumbnail from the shared cache, held while its place is near the screen. The
 * other size stands in for it until it arrives, and stays when it cannot be loaded.
 */
export function useThumbnail(
  { sha256, thumbnail_url }: Pick<Artwork, "sha256" | "thumbnail_url">,
  size: ThumbnailSize,
  /** Its place is about to come near. */
  soon = false,
): Thumbnail {
  const placeRef = useRef<HTMLDivElement>(null);
  const [nearNow, setNear] = useState(false);
  const near = nearNow || soon;
  const [{ entry, swapped }, setShown] = useState<Shown>(() => ({
    entry: thumbnailCache.peek(sha256, size),
    swapped: false,
  }));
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
    const hold = thumbnailCache.hold({ sha256, thumbnail_url }, size, place);
    hold.entry.then(
      (loaded) => {
        if (active) {
          setShown((before) =>
            before.entry === loaded
              ? before
              : { entry: loaded, swapped: before.entry !== undefined },
          );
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
  }, [near, sha256, thumbnail_url, size]);

  // What it shows stays in memory by itself, also while another size is on its way.
  useEffect(() => {
    const place = placeRef.current;
    return near && entry && place
      ? thumbnailCache.keep(entry, place)
      : undefined;
  }, [near, entry]);

  // An evicted entry's address no longer works.
  const src = entry && thumbnailCache.has(entry) ? entry.url : undefined;
  return {
    placeRef,
    state: src ? "loaded" : failed ? "unavailable" : "loading",
    image: {
      src,
      // Not an empty frame first, when the screen comes here from afar, or when
      // another size was there already.
      decoding: soon || swapped ? "sync" : "async",
    },
  };
}
