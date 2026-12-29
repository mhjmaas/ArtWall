import { useEffect, useRef, useState } from "react";
import { useLanguage } from "@/hooks/useLanguage";
import { type Artwork } from "@/lib/api";
import { asError } from "@/lib/requestErrors";
import { requestArtwork, type CompleteArtwork } from "@/lib/completeArtwork";
import { toAddress } from "@/lib/navigation/addressText";

interface LoadedArtwork {
  /** Only what the wall knows until the artwork's own response arrives. */
  artwork: Artwork | CompleteArtwork | null;
  error: Error | null;
  replace: (artwork: CompleteArtwork) => void;
}

/**
 * Count the snapshots after the first one, which the page opened with. Until that is
 * there, a switch of the language counts: the first snapshot can be from after it, while
 * the artwork loaded before.
 */
function useLaterSnapshots(snapshot: number | null): number {
  const { served } = useLanguage();
  const [seen, setSeen] = useState({ snapshot, served, later: 0 });
  if (snapshot === seen.snapshot && served === seen.served) {
    return seen.later;
  }
  const isLater =
    seen.snapshot === null
      ? served !== seen.served
      : snapshot !== seen.snapshot;
  const later = seen.later + (isLater ? 1 : 0);
  setSeen({ snapshot, served, later });
  return later;
}

/**
 * Load one artwork, showing what the wall already knows about it meanwhile. Every
 * catalog snapshot loads it again, because someone else may have edited it.
 */
export function useArtwork(
  artworkId: string,
  known: Artwork | undefined,
  snapshot: number | null,
): LoadedArtwork {
  const [loaded, setLoaded] = useState<CompleteArtwork | null>(null);
  const [failure, setFailure] = useState<{ id: string; error: Error } | null>(
    null,
  );
  const laterSnapshots = useLaterSnapshots(snapshot);
  const replacedRef = useRef(0);
  // Changes finish between renders, and may be about an artwork from before.
  const shownIdRef = useRef(artworkId);
  shownIdRef.current = artworkId;

  useEffect(() => {
    const controller = new AbortController();
    const replaced = replacedRef.current;
    requestArtwork(`/api/art/${toAddress(artworkId)}`, {
      signal: controller.signal,
    })
      .then((artwork) => {
        // One that a change returned in the meantime is newer.
        if (!controller.signal.aborted && replacedRef.current === replaced) {
          setLoaded(artwork);
        }
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          setFailure({ id: artworkId, error: asError(error) });
        }
      });
    return () => {
      controller.abort();
      setFailure(null);
    };
  }, [artworkId, laterSnapshots]);

  // Until the effect runs, these are still about the artwork before this one.
  const current = loaded?.id === artworkId ? loaded : null;
  return {
    artwork: current ?? known ?? null,
    // What has loaded before stays. Whether the artwork is gone is told elsewhere.
    error: !current && failure?.id === artworkId ? failure.error : null,
    replace: (updated) => {
      if (updated.id === shownIdRef.current) {
        replacedRef.current += 1;
        setLoaded(updated);
      }
    },
  };
}
