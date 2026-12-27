import { useRef, useState } from "react";
import { type Artwork } from "@/lib/api";
import { errorMessage } from "@/lib/requestErrors";
import { requestArtwork, type CompleteArtwork } from "@/lib/completeArtwork";
import { toAddress } from "@/lib/navigation/addressText";

export interface Favorite {
  isFavorite: boolean;
  pending: boolean;
  error: string | null;
  toggle: () => void;
}

interface Change {
  artworkId: string;
  /** Null while it is being saved. */
  error: string | null;
}

/**
 * Mark an artwork as a Favorite, or stop marking it. A change that is under way
 * finishes after the page moves on, so that the wall always learns the result.
 */
export function useFavorite(
  artwork: Artwork | null,
  onChange: (artwork: CompleteArtwork) => void,
): Favorite {
  const [change, setChange] = useState<Change | null>(null);
  const savingRef = useRef(new Set<string>());
  const current = change?.artworkId === artwork?.id ? change : null;

  const toggle = async () => {
    if (!artwork || savingRef.current.has(artwork.id)) {
      return;
    }
    const artworkId = artwork.id;
    const finish = (result: Change | null) =>
      setChange((latest) =>
        latest?.artworkId === artworkId ? result : latest,
      );
    savingRef.current.add(artworkId);
    setChange({ artworkId, error: null });
    try {
      const updated = await requestArtwork(
        `/api/art/${toAddress(artworkId)}/favorite`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ favorite: !artwork.favorite }),
        },
      );
      onChange(updated);
      finish(null);
    } catch (reason: unknown) {
      finish({
        artworkId,
        error: `Favorite could not be updated. Try again. ${errorMessage(reason)}`,
      });
    } finally {
      savingRef.current.delete(artworkId);
    }
  };

  return {
    isFavorite: artwork?.favorite ?? false,
    pending: current !== null && current.error === null,
    error: current?.error ?? null,
    toggle: () => void toggle(),
  };
}
