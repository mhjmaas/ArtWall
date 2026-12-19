import { useEffect, useRef, useState } from "react";
import { errorMessage, requestArtwork, type Artwork } from "./api";

interface FavoriteButtonProps {
  artwork: Artwork;
  onChange: (artwork: Artwork) => void;
  className?: string;
}

export default function FavoriteButton({
  artwork,
  onChange,
  className = "",
}: FavoriteButtonProps) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestRef = useRef<AbortController | null>(null);

  useEffect(() => {
    setPending(false);
    setError(null);
    return () => {
      requestRef.current?.abort();
      requestRef.current = null;
    };
  }, [artwork.id]);

  const label = artwork.favorite
    ? `Unfavorite ${artwork.title}`
    : `Favorite ${artwork.title}`;

  const toggleFavorite = async () => {
    if (requestRef.current !== null) {
      return;
    }
    const controller = new AbortController();
    requestRef.current = controller;
    setPending(true);
    setError(null);
    let updated: Artwork;
    try {
      updated = await requestArtwork(
        `/api/art/${encodeURIComponent(artwork.id)}/favorite`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ favorite: !artwork.favorite }),
          signal: controller.signal,
        },
      );
    } catch (reason: unknown) {
      if (controller.signal.aborted) {
        return;
      }
      requestRef.current = null;
      setPending(false);
      setError(`Favorite could not be updated. Try again. ${errorMessage(reason)}`);
      return;
    }
    if (controller.signal.aborted) {
      return;
    }
    requestRef.current = null;
    setPending(false);
    onChange(updated);
  };

  return (
    <span
      className={`inline-flex flex-col items-end gap-1 ${className}`}
    >
      <button
        type="button"
        className={`flex h-10 w-10 flex-none cursor-pointer items-center justify-center border bg-ground/80 transition-colors motion-reduce:transition-none hover:border-accent hover:text-accent focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-accent disabled:cursor-wait disabled:opacity-55 ${artwork.favorite ? "border-accent text-accent" : "border-line text-ink"}`}
        aria-label={label}
        aria-pressed={artwork.favorite}
        aria-busy={pending}
        title={label}
        disabled={pending}
        onClick={() => void toggleFavorite()}
      >
        <svg
          viewBox="0 0 24 24"
          className="h-5 w-5"
          aria-hidden="true"
        >
          <path
            d="M12 2.5l2.9 5.88 6.49.94-4.7 4.58 1.11 6.46L12 17.31l-5.8 3.05 1.11-6.46-4.7-4.58 6.49-.94L12 2.5z"
            fill={artwork.favorite ? "currentColor" : "none"}
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinejoin="round"
          />
        </svg>
      </button>
      {error && (
        <span role="alert" className="max-w-48 border border-accent p-2 text-right text-[0.82rem] leading-tight text-ink">
          {error}
        </span>
      )}
    </span>
  );
}
