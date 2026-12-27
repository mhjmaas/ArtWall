import { useEffect, useRef, useState } from "react";
import { type Artwork } from "@/lib/api";
import { errorMessage } from "@/lib/requestErrors";
import { requestArtwork, type CompleteArtwork } from "@/lib/completeArtwork";
import { toAddress } from "@/lib/navigation/addressText";

interface LoadedArtwork {
  /** Only what the wall knows until the artwork's own response arrives. */
  artwork: Artwork | CompleteArtwork | null;
  error: string | null;
  replace: (artwork: CompleteArtwork) => void;
}

/** Count the snapshots after the first one, which the page opened with. */
function useLaterSnapshots(snapshot: number | null): number {
  const [seen, setSeen] = useState({ snapshot, later: 0 });
  if (snapshot === seen.snapshot) {
    return seen.later;
  }
  const later = seen.later + (seen.snapshot === null ? 0 : 1);
  setSeen({ snapshot, later });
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
  const [failure, setFailure] = useState<{ id: string; text: string } | null>(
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
          setFailure({ id: artworkId, text: errorMessage(error) });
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
    error: !current && failure?.id === artworkId ? failure.text : null,
    replace: (updated) => {
      if (updated.id === shownIdRef.current) {
        replacedRef.current += 1;
        setLoaded(updated);
      }
    },
  };
}
