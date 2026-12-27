import { useEffect, useState } from "react";
import { requestArtworkPage, type Artwork } from "@/lib/api";
import { errorMessage } from "@/lib/requestErrors";
import { filterParameters } from "@/lib/navigation/filterParameters";
import type { FilterState } from "@/lib/wallState";

export interface TitleMatches {
  items: Artwork[];
  total: number;
  error: string | null;
  /** The titles that the words ask for are not here yet. */
  loading: boolean;
  reload: () => void;
}

interface Answer extends Omit<TitleMatches, "loading" | "reload"> {
  url: string | null;
}

const NONE: Answer = { url: null, items: [], total: 0, error: null };

/** The address of the first artworks with the words in their title. */
function titlesUrl(filters: FilterState, limit: number): string {
  const parameters = filterParameters({ ...filters, query: "" });
  parameters.set("title", filters.query);
  parameters.set("limit", String(limit));
  return `/api/art?${parameters.toString()}`;
}

/**
 * Find artworks by title, among those that match the filters. The titles before
 * stay until the new ones arrive, and an answer to older words is never shown.
 */
export function useTitleMatches(
  filters: FilterState,
  limit: number,
  snapshot: number | null,
): TitleMatches {
  const url = filters.query.trim() ? titlesUrl(filters, limit) : null;
  const [answer, setAnswer] = useState(NONE);
  const [reloads, setReloads] = useState(0);

  useEffect(() => {
    if (url === null) {
      // So that the next words do not start with the titles for these.
      setAnswer(NONE);
      return;
    }
    const request = new AbortController();
    requestArtworkPage(url, { signal: request.signal }).then(
      ({ items, total }) => {
        if (!request.signal.aborted) {
          setAnswer({ url, items, total, error: null });
        }
      },
      (reason: unknown) => {
        if (!request.signal.aborted) {
          setAnswer({ ...NONE, url, error: errorMessage(reason) });
        }
      },
    );
    return () => request.abort();
  }, [url, snapshot, reloads]);

  const { items, total, error } = url === null ? NONE : answer;
  return {
    items,
    total,
    error,
    loading: url !== null && answer.url !== url,
    reload: () => setReloads((count) => count + 1),
  };
}
