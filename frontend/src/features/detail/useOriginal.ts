import { useEffect, useState, type ComponentProps } from "react";
import type { Artwork } from "@/lib/api";
import { withPrefix } from "@/lib/navigation/prefix";
import type { PictureState } from "@/components/FramedPicture";

const ORIGINAL_TIMEOUT_MS = 30_000;
// Passing artworks quickly should not load every original on the way.
const REST_MS = 250;

export interface Original {
  state: PictureState;
  image: Pick<ComponentProps<"img">, "ref" | "src" | "onLoad" | "onError">;
  retry: () => void;
}

/** Stop loading an original that leaves the page, so the next one is not behind it. */
function stopWhenRemoved(image: HTMLImageElement | null) {
  return () => image?.removeAttribute("src");
}

/**
 * Load an artwork's original, giving up when it takes too long. After moving from
 * another artwork it waits until the user rests on this one.
 */
export function useOriginal(artwork: Artwork | null, moved: boolean): Original {
  const src = artwork ? withPrefix(artwork.original_url) : undefined;
  // Both name their original, so they end when another artwork takes over.
  const [result, setResult] = useState<{ src: string; state: PictureState }>();
  const [restingOn, setRestingOn] = useState<string>();
  const state = src && result?.src === src ? result.state : "loading";
  const wanted = !moved || restingOn === src;

  useEffect(() => {
    if (!src || wanted) {
      return;
    }
    const timeout = window.setTimeout(() => setRestingOn(src), REST_MS);
    return () => window.clearTimeout(timeout);
  }, [src, wanted]);

  useEffect(() => {
    if (!src || !wanted || state !== "loading") {
      return;
    }
    const timeout = window.setTimeout(
      () => setResult({ src, state: "unavailable" }),
      ORIGINAL_TIMEOUT_MS,
    );
    return () => window.clearTimeout(timeout);
  }, [src, wanted, state]);

  const finish = (finished: PictureState) => {
    if (src) {
      setResult({ src, state: finished });
    }
  };
  return {
    state,
    image: {
      ref: stopWhenRemoved,
      src: wanted ? src : undefined,
      onLoad: ({ currentTarget }) => {
        // A large original takes a moment to decode. The thumbnail stays until
        // then; a failure to decode ahead of time does not stop the browser.
        const show = () => {
          // Giving up in the meantime takes the image off the page.
          if (currentTarget.isConnected) {
            finish("loaded");
          }
        };
        currentTarget.decode().then(show, show);
      },
      onError: () => finish("unavailable"),
    },
    retry: () => finish("loading"),
  };
}
