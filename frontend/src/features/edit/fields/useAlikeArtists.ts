import { useEffect, useState } from "react";
import { requestAlikeArtists } from "@/features/edit/api";

// Long enough to skip the letters in between, and too short to notice.
const PAUSE_MS = 150;
// In shorter words, each letter counts.
const MIN_LETTERS = 4;
const NONE: string[] = [];

/**
 * Find the artists whose names are like what is typed, once the typing pauses. Those
 * before stay until the new ones arrive. Without an answer there are just none, because
 * the names with the typed words are suggested anyway.
 */
export function useAlikeArtists(typed: string | null): string[] {
  const [artists, setArtists] = useState(NONE);
  const query = typed?.trim() ?? "";
  const asks = query.length >= MIN_LETTERS;

  useEffect(() => {
    if (!asks) {
      // So that the next name does not start with those for this one.
      setArtists(NONE);
      return;
    }
    const request = new AbortController();
    const pause = setTimeout(() => {
      requestAlikeArtists(query, request.signal).then(
        (found) => {
          if (!request.signal.aborted) {
            setArtists(found);
          }
        },
        () => {
          if (!request.signal.aborted) {
            setArtists(NONE);
          }
        },
      );
    }, PAUSE_MS);
    return () => {
      clearTimeout(pause);
      request.abort();
    };
  }, [query, asks]);

  return asks ? artists : NONE;
}
